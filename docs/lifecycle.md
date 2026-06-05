# JobPilot — Application Lifecycle & Feature Reference

This document traces the full lifecycle of the application, from container boot through every user-facing feature. Each section links behavior to the source files responsible.

---

## 1. Startup

**Entry point:** `backend/main.py`

### Step-by-step boot sequence

| Order | What happens | Source |
|---|---|---|
| 1 | `load_dotenv()` runs at module import — populates `ANTHROPIC_API_KEY`, `JSEARCH_API_KEY` before any API client initializes | `main.py:5` |
| 2 | FastAPI app created with CORS middleware (all origins allowed) | `main.py:35–42` |
| 3 | All routers registered (see table below) | `main.py:44–49` |
| 4 | **Lifespan startup** fires before the server accepts any requests | `main.py:22–31` |
| 4a | `init_db()` — creates `feedback.db` at `data/feedback.db` and runs `CREATE TABLE IF NOT EXISTS` for three tables | `learning/feedback_store.py:33` |
| 4b | `load_snapshot()` — reads `data/jobs_snapshot.parquet`; if missing, logs a warning and returns empty DataFrame (server still starts) | `analytics/market.py:52` |
| 4c | `compute_analytics(df)` — pre-computes market stats and stores result in `app.state.analytics_cache` | `analytics/market.py:125` |
| 5 | Server begins accepting requests |  |

### Router map

| Prefix | Module | Endpoints |
|---|---|---|
| `/api` | `api/routes/jobs.py` | job search, match, refresh |
| `/api` | `api/routes/feedback.py` | thumbs up/down feedback |
| `/api` | `api/routes/resume.py` | resume generation |
| `/api` | `api/routes/analytics.py` | market dashboard data |
| `/parse-resume` | `api/routes/resume.py` (parse_router) | PDF resume parsing (no prefix — matches Streamlit frontend) |
| `/health` | `api/routes/health.py` | liveness check |

### SQLite tables created at startup

| Table | Purpose |
|---|---|
| `feedback` | Stores every user like/dislike action with `job_id`, `action`, `state_key`, `reward`, `timestamp` |
| `weights` | Single-row table (id=1) holding the current scorer weight vector as JSON |
| `qtable` | Q-Learning state→action value table, keyed on `(state_key, action)` |

**Default scorer weights** (loaded from `feedback_store.py` if no learned weights exist yet):

| Weight | Feature | Default |
|---|---|---|
| `w1_embedding` | BGE embedding similarity | 0.35 |
| `w2_skill` | Skill overlap | 0.30 |
| `w3_salary` | Salary match | 0.15 |
| `w4_location` | Location match | 0.10 |
| `w5_industry` | Industry match | 0.10 |

### Analytics pre-computed at startup

`compute_analytics()` runs against the full Parquet snapshot and caches:
- Top 20 tech skills (scanned from job description text, not the `skills` column)
- Salary distribution histogram (jobs with `salary_min` between $20K–$300K)
- US state / remote location breakdown

If the snapshot is missing, analytics endpoints return empty data — no crash.

---

## 2. Resume Upload — `POST /parse-resume`

**Triggered by:** user dropping a PDF on the Profile Setup page (frontend `app/main.py:539`)

**Route:** `parse_router` in `backend/api/routes/resume.py:47` (mounted without the `/api` prefix)

### Step-by-step

| Step | What happens | Source |
|---|---|---|
| 1 | FastAPI reads the uploaded file bytes (`await file.read()`) | `routes/resume.py:50` |
| 2 | `parse_resume(pdf_bytes)` is called | `resume/parser.py:53` |
| 3 | **Text extraction** — `pdfplumber` opens the PDF in memory, iterates every page, calls `page.extract_text()`, joins results with newlines | `resume/parser.py:41–50` |
| 4 | If the extracted text is blank, an empty profile is returned immediately (no LLM call) | `resume/parser.py:60–64` |
| 5 | Full `raw_text` is preserved unmodified for downstream resume tailoring; the **prompt only receives the first 3,000 characters** to keep the Claude call fast and cheap | `resume/parser.py:67` |
| 6 | **Claude API call** — `claude-haiku-4-5-20251001`, max 1,024 tokens, single user message with `PARSE_PROMPT` | `resume/parser.py:70–77` |
| 7 | Claude returns JSON; the code defensively finds the first `{` and last `}` to strip any markdown fencing or trailing text | `resume/parser.py:80–88` |
| 8 | JSON is parsed and list/int fields are normalized (`skills`, `target_roles` → lists; `years_experience` → int) | `resume/parser.py:90–92` |
| 9 | `raw_text` (full, untruncated) is injected into the profile dict under key `"raw_text"` | `resume/parser.py:93` |
| 10 | The full profile dict is returned as JSON to the frontend | `routes/resume.py:51` |

### What Claude is asked to extract

The `PARSE_PROMPT` (`parser.py:18`) instructs the model to return **only** a JSON object with these fields:

| Field | Type | Notes |
|---|---|---|
| `name` | string | Full name |
| `current_title` | string | Most recent job title |
| `skills` | list[string] | All technical skills, frameworks, tools |
| `years_experience` | int | Total professional years; 0 for students |
| `education` | string | Highest degree + institution |
| `target_roles` | list[string] | 2–3 inferred target roles if not stated |
| `summary` | string | 2–3 sentence professional summary |

### What the frontend does with the response

Back in `app/main.py:547–558`:
- `raw_text` is popped out and stored in `session_state.uploaded_resume_text` — never shown in the UI but sent to the resume generator later
- All other fields are merged into `session_state.profile` to pre-fill the form
- Parsed skills are synced into the `skills_ms` multiselect widget state (deduped case-insensitively)
- `parsed_resume_filename` is set to the uploaded filename so the parse only fires **once per file**, preventing an infinite rerun loop

### Error handling

| Failure mode | Behavior |
|---|---|
| Empty PDF (scanned image, no text layer) | Returns empty profile immediately, no LLM call |
| Claude returns malformed JSON | Logs error, returns empty profile with `raw_text` preserved |
| Any other exception | Logs error, returns empty profile with `raw_text` preserved |

In all failure cases the server returns HTTP 200 with an empty-ish profile — the frontend will show a partially pre-filled form rather than an error page.

---

## 3. Job Matching — `POST /api/search`

**Triggered by:** user clicking "Find My Best Matches →" on the Profile Setup page (`app/main.py:708`)

**Route:** `api/routes/jobs.py:60` — `search_jobs()`

### Step-by-step

| Step | What happens | Source |
|---|---|---|
| 1 | Profile dict from session state is sent as JSON body | `app/main.py:708` |
| 2 | **Query text built** from profile: `"{target_roles}. Skills: {skills}. Location: {locations}."` | `jobs.py:52–57` |
| 3 | **BGE embed** — `BAAI/bge-small-en-v1.5` encodes the query string into a 384-dim vector (model is lazy-loaded on first request and reused) | `jobs.py:66–67` |
| 4 | **Q-Learning weights loaded** from SQLite `weights` table (falls back to defaults if no feedback yet) | `jobs.py:70` |
| 5 | **ANN retrieval** — ChromaDB cosine ANN search returns top 200 candidates with metadata + cosine distance converted to similarity (`1 - distance`) | `matching/retrieval.py:27–55` |
| 6 | **Hard filters applied** — any job failing a filter is dropped entirely (not downranked) | `matching/filters.py:32` |
| 7 | **Weighted linear scoring** — each surviving job gets a composite score | `matching/scorer.py:101` |
| 8 | **Target-role title bonus** — jobs whose title contains any of the user's target roles get +0.15 score, capped at 1.0 | `matching/scorer.py:208–217` |
| 9 | **Diversity cap** — max 2 jobs per company, max 3 jobs with the same normalized title; relaxed to 3/company if fewer than 10 results remain | `matching/scorer.py:219–223` |
| 10 | **Top N sliced** (default 20) | `matching/scorer.py:223` |
| 11 | **Description enriched** — full description looked up from in-memory Parquet cache; JSearch jobs fall back to parsing `embed_text` | `jobs.py:84–102` |
| 12 | **Explanations generated** — rule-based text built from `score_breakdown` (no LLM call) | `matching/explain.py:7` |
| 13 | **Flags generated** — warning string if experience required exceeds user's cap, or visa not confirmed | `matching/explain.py:64` |
| 14 | Results returned as `SearchResponse` with `jobs`, `total_candidates`, `weights_used` | `jobs.py:130` |

---

### Hard filters (`matching/filters.py`)

A job is **dropped** if it fails any of these checks:

| # | Filter | Profile field(s) used |
|---|---|---|
| 1 | `salary_min` listed and below user minimum | `salary_min` |
| 2 | Location not in user's preferred list and not remote | `locations` |
| 3 | Experience required exceeds user's `max_experience_years` | `max_experience_years` |
| 4 | Company size below `min_company_size` (when both are known) | `min_company_size` |
| 5 | `needs_visa=True` and job does not flag `sponsors_visa` | `needs_visa` |
| 6 | Job type in `exclude_job_types` (visa users automatically add contract/temp/freelance/part-time) | `exclude_job_types`, `needs_visa` |
| 7 | Industry or title matches `excluded_industries` (defense keywords also caught in title) | `excluded_industries` |
| 8 | Job title matches non-English patterns (German/EU postings in Kaggle dataset) | — |
| 9 | `exclude_senior=True` and title contains senior/staff/principal/director/VP | `exclude_senior` |
| 10 | `exclude_junior=True` and title contains junior/entry/associate/intern | `exclude_junior` |

---

### Scoring formula (`matching/scorer.py`)

```
score = w1 * embedding_sim
      + w2 * skill_overlap
      + w3 * salary_score
      + w4 * location_score
      + w5 * industry_score
```

| Component | How it's computed |
|---|---|
| `embedding_sim` | ChromaDB cosine similarity from ANN step (already computed) |
| `skill_overlap` | `len(user_skills ∩ job_skills) / len(user_skills)` — falls back to scanning `embed_text` if `skills` field is sparse |
| `salary_score` | `(job_salary - user_min) / (0.5 * user_min)`, capped 0–1; neutral 0.5 when either is unknown |
| `location_score` | 1.0 if remote or preferred city; 0.5 if US; 0.3 otherwise |
| `industry_score` | 1.0 if preferred industry matches; 0.5 neutral |

Default weights: `w1=0.35, w2=0.30, w3=0.15, w4=0.10, w5=0.10` — updated by Q-Learning after each feedback action.

---

### What the frontend does with the response

Back in `app/main.py:711–719`:
- `jobs` list stored in `session_state.jobs`
- `weights_used` stored in `session_state.weights` (displayed in the sidebar Adaptive Weights expander)
- If 0 matches returned, a warning is shown with guidance to relax filters
- If matches found, the page switches to "Job Matches" and `st.rerun()` is called

## 3. Ranking Pipeline — _coming soon_

## 4. Adaptive Learning (Q-Learning) — _coming soon_

## 5. Resume Generation — _coming soon_

## 6. Analytics Dashboard — _coming soon_

## 7. Shutdown

The lifespan context manager logs `"Shutting down."` — no cleanup tasks are currently registered beyond that. SQLite connections are closed per-request (context manager in `get_connection()`).
