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
| `w1_embedding` | BGE embedding similarity | 0.33 |
| `w2_skill` | Skill overlap | 0.28 |
| `w3_salary` | Salary match | 0.14 |
| `w4_location` | Location match | 0.10 |
| `w5_industry` | Industry match | 0.10 |
| `w6_experience` | Experience proximity | 0.05 |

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
| 9 | **Experience proximity modifier** — jobs whose required experience is within 1 year of the user's actual years get +0.05; jobs with a gap of 4+ years get −0.05; jobs with no stated requirement are unaffected | `matching/scorer.py:219–231` |
| 10 | **Diversity cap** — max 2 jobs per company, max 3 jobs with the same normalized title; relaxed to 3/company if fewer than 10 results remain | `matching/scorer.py:233–237` |
| 11 | **Top N sliced** (default 20) | `matching/scorer.py:237` |
| 12 | **Description enriched** — full description looked up from in-memory Parquet cache; JSearch jobs fall back to parsing `embed_text` | `jobs.py:84–102` |
| 13 | **Explanations generated** — rule-based text built from `score_breakdown` (no LLM call) | `matching/explain.py:7` |
| 14 | **Flags generated** — warning string if experience required exceeds user's cap, or visa not confirmed | `matching/explain.py:64` |
| 15 | Results returned as `SearchResponse` with `jobs`, `total_candidates`, `weights_used` | `jobs.py:130` |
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
      + w6 * experience_score
      + target_role_bonus    (unweighted, +0.15 if title matches target role)
```

| Component | How it's computed |
|---|---|
| `embedding_sim` | ChromaDB cosine similarity from ANN step (already computed) |
| `skill_overlap` | `len(user_skills ∩ job_skills) / len(user_skills)` — falls back to scanning `embed_text` if `skills` field is sparse |
| `salary_score` | `(job_salary - user_min) / (0.5 * user_min)`, capped 0–1; neutral 0.5 when either is unknown |
| `location_score` | 1.0 if remote or preferred city; 0.5 if US; 0.3 otherwise |
| `industry_score` | 1.0 if preferred industry matches; 0.5 neutral |
| `experience_score` | 1.0 if gap ≤ 1yr; 0.75 if gap = 2yr; 0.5 if gap = 3yr; 0.25 if gap ≥ 4yr; 0.5 neutral when either side unknown |
| `target_role_bonus` | +0.15 (unweighted) if job title contains any of the user's target roles, capped at 1.0 |

Default weights: `w1=0.33, w2=0.28, w3=0.14, w4=0.10, w5=0.10, w6=0.05` (sum = 1.0) — all six updated by Q-Learning after each feedback action. `target_role_bonus` is the only modifier that sits outside Q-Learning.

---

### Effect of Q-Learning on the Job Matches page

`w6_experience` starts at 0.05 and is updated the same way as all other weights — every Accept/Reject triggers a ±0.02 nudge on whichever signal scored highest for that job, followed by re-normalization. Growing `w6_experience` shrinks the other five weights proportionally.

**What this means for the listing:** the job list is re-ranked immediately after every feedback action using the updated weights. Jobs whose required experience closely matches the user's years (gap ≤ 1) score higher; jobs where the user is heavily over- or under-qualified score lower. The effect is proportional to how much `w6_experience` has grown — at the default 0.05 weight, a perfect experience match contributes 0.05 to the total score; if Q-Learning grows it to 0.15, that same match contributes 0.15.

**What is not affected:** hard filters (run before scoring), Accepted Jobs page (saved snapshots, not re-ranked), resume generation, and Market Analytics.

### What the frontend does with the response

Back in `app/main.py:711–719`:
- `jobs` list stored in `session_state.jobs`
- `weights_used` stored in `session_state.weights` (displayed in the sidebar Adaptive Weights expander)
- If 0 matches returned, a warning is shown with guidance to relax filters
- If matches found, the page switches to "Job Matches" and `st.rerun()` is called

## 4. Adaptive Learning (Q-Learning) — `POST /api/feedback`

**Triggered by:** user clicking Accept, Reject, or Skip on any job card (`app/main.py:1001–1015`)

**Route:** `api/routes/feedback.py:12`

### Step-by-step

| Step | What happens | Source |
|---|---|---|
| 1 | Frontend sends `{job, profile, action}` to `/api/feedback` | `app/main.py:406` |
| 2 | `process_feedback()` maps action to reward: accept=+1.0, reject=−1.0, skip=0.0 | `qlearning.py:138–139` |
| 3 | `discretize_state()` converts `score_breakdown` into a state key string: `"skill_bucket\|salary_bucket\|location_match\|embedding_bucket"` e.g. `"high\|exceeds\|yes\|med"` | `qlearning.py:52–86` |
| 4 | Full Q-table and current scorer weights loaded from SQLite | `qlearning.py:143–144` |
| 5 | **Action selection** — deterministic (not epsilon-greedy): finds the highest-scoring signal in `score_breakdown`, maps accept → `boost_<signal>`, reject → `decay_<signal>`, skip → `no_op` | `qlearning.py:146–171` |
| 6 | **Bellman update:** `Q(s,a) ← Q(s,a) + α * [r + γ * max_a' Q(s',a') − Q(s,a)]` with α=0.1, γ=0.9 | `qlearning.py:174–180` |
| 7 | Updated Q-value written to `qtable` table (upsert on `(state_key, action)`) | `qlearning.py:183`, `feedback_store.py:98` |
| 8 | `_apply_action()` nudges the matching scorer weight by ±0.02, clamps each weight to [0.05, 0.60], re-normalizes all six weights to sum to 1.0 — so growing one weight proportionally shrinks the others | `qlearning.py:103–125` |
| 9 | New weights written to `weights` table (single-row upsert at id=1) | `qlearning.py:187`, `feedback_store.py:76` |
| 10 | Feedback row inserted into `feedback` table with `job_id`, `action`, `state_key`, `reward`, `timestamp` | `qlearning.py:190`, `feedback_store.py:58` |
| 11 | Route returns `{updated_weights, feedback_count}` | `feedback.py:17` |
| 12 | Frontend stores new weights in `session_state.weights`; sidebar Adaptive Weights expander re-renders progress bars | `app/main.py:414–416` |
| 13 | Frontend immediately re-calls `/api/search` with the new weights active so the job list re-ranks in real time | `app/main.py:415–421` |

### State discretization buckets

| Dimension | Buckets | Threshold |
|---|---|---|
| Skill overlap | low / med / high | <0.4 / <0.7 / ≥0.7 |
| Salary score | below / meets / exceeds | =0 / <0.5 / ≥0.5 |
| Location match | yes / no | score ≥1.0 = yes |
| Embedding similarity | low / med / high | <0.6 / <0.8 / ≥0.8 |

### Q-Learning hyperparameters

| Parameter | Symbol | Value |
|---|---|---|
| Learning rate | α | 0.1 |
| Discount factor | γ | 0.9 |
| Exploration rate | ε | 0.1 (defined but unused — action selection is deterministic) |
| Weight nudge per update | — | ±0.02 |
| Weight floor / ceiling | — | 0.05 / 0.60 |

### Weight action space

13 actions: `boost_embedding`, `boost_skill`, `boost_salary`, `boost_location`, `boost_industry`, `boost_experience`, `decay_embedding`, `decay_skill`, `decay_salary`, `decay_location`, `decay_industry`, `decay_experience`, `no_op`.

---

## 5. Resume Generation — `POST /api/generate-resume`

**Triggered by:** user clicking "📄 Resume" on a job card (Job Matches page) or "Generate Resume" on the Accepted Jobs page

**Route:** `api/routes/resume.py:12`

The backend takes two different paths depending on whether the user uploaded a PDF resume at profile setup.

### Path A — Original resume uploaded (tailored rewrite)

| Step | What happens | Source |
|---|---|---|
| 1 | Frontend sends `{profile, job, matched_skills, original_resume_text}` — `original_resume_text` is the full text extracted at upload time (up to 4,000 chars sent to Claude) | `app/main.py:375–400` |
| 2 | Route detects `original_resume_text` is non-empty → calls `generate_resume_from_original()` | `routes/resume.py:23–28` |
| 3 | `TAILORED_USER_PROMPT` is filled with original resume text, job title, company, full job description, and matched skills | `generator.py:282–289` |
| 4 | **Claude Haiku call** — system prompt instructs: keep contact info, job titles, company names, dates, and education verbatim; rewrite bullets and summary to match the JD; do not invent experience | `generator.py:290–295` |
| 5 | Response text is scanned for first `{` / last `}` to strip any markdown fencing | `generator.py:296–300` |
| 6 | JSON parsed into `resume_data` dict | `generator.py:301` |
| 7 | `_compute_changes()` compares each summary sentence and each bullet against the original text using 5-word phrase overlap — returns `{summary: bool, experience: [[bool, ...], ...]}` | `generator.py:243–270` |
| 8 | `render_resume_pdf()` builds a letter-size PDF with reportlab (name header, HR rule, Summary, Skills, Experience, Education sections) | `generator.py:93–190` |
| 9 | Returns `{pdf_b64, resume_data, changes}` | `routes/resume.py:37–41` |

### Path B — No original resume (profile-only generation)

| Step | What happens | Source |
|---|---|---|
| 1 | `original_resume_text` is empty → calls `generate_resume_json()` | `routes/resume.py:29–35` |
| 2 | `RESUME_PROMPT` filled with profile fields + matched skills + first 500 chars of job description | `generator.py:67–78` |
| 3 | **Claude Haiku call** — builds resume from scratch; instructed not to invent experience | `generator.py:80–84` |
| 4 | JSON parsed, PDF rendered | `generator.py:85–90`, `193–196` |
| 5 | Returns `{pdf_b64, resume_data, changes: {}}` — no diff markers since there is no original to compare | `routes/resume.py:37–41` |

### What the frontend does with the response

Back in `app/main.py:1023–1034`:
- `pdf_bytes` decoded from base64
- `session_state.resumes[job_id]` populated with `{pdf_bytes, resume_text, changes, job_title, company, timestamp}`
- `resume_job_ids` set updated so the button label switches to "🔄 Regenerate"
- `preview_resume_id` set to this job's ID so Resume Preview opens it immediately
- Resume Preview page renders the `changes` dict as yellow highlights on rewritten sections

### PDF rendering (reportlab)

`render_resume_pdf()` produces a letter-size document with 0.65-inch margins. Sections rendered in order: name (centered, 15pt bold), contact line (centered, 8.5pt grey), horizontal rule, Professional Summary, Skills (chunked into rows of 8, separated by `·`), Experience (title bold + company/dates subline + bullets with `•` prefix), Education. XML special characters in bullet text are escaped before rendering.

---

## 6. Analytics Dashboard — `GET /api/analytics`

**Triggered by:** user navigating to the Market Analytics page (`app/main.py:1256`)

**Route:** `api/routes/analytics.py:9`

### Step-by-step

| Step | What happens | Source |
|---|---|---|
| 1 | At startup, `compute_analytics()` already ran against the full SQLite jobs DB and stored results in `app.state.analytics_cache` | `main.py:27–29`, `market.py:125` |
| 2 | Frontend calls `GET /api/analytics` | `app/main.py:1256` |
| 3 | Route checks `app.state.analytics_cache` — if populated, returns it directly with no recomputation | `analytics.py:11–14` |
| 4 | If cache is empty (edge case), `load_snapshot()` reads from SQLite via `db.jobs.as_dataframe()` and `compute_analytics()` is called | `analytics.py:13–14`, `market.py:50–56` |
| 5 | Response returned as `AnalyticsResponse` Pydantic model | `analytics.py:15` |

### The five aggregations inside `compute_analytics()`

| Aggregation | Method | Detail |
|---|---|---|
| `total_jobs` | `len(df)` | Raw row count from jobs DB |
| `top_skills` | `top_skills(df, n=20)` | Regex scan of `description` text for 40 known tech terms; counts how many postings mention each; sorted descending, top 20 returned |
| `salary_distribution` | `salary_distribution(df, bins=8)` | Uses `salary_min` column; filters $20K–$300K; `pd.cut` into 8 equal-width bins; returns `[{range, count}]` |
| `jobs_by_location` | `jobs_by_location(df, top_n=15)` | Keeps only US cities + Remote (filters by state abbreviation or "Remote" regex); normalizes Remote variants to "Remote (any)"; top 15 by posting count |
| `remote_vs_onsite` | `remote_vs_onsite(df)` | `remote` flag column OR location string starting with "Remote"; returns `{remote: int, onsite: int}` |
| `avg_salary` | `avg_salary(df)` | Mean of `salary_min` in $20K–$300K range |

### What the frontend renders

| Widget | Data field | Chart type |
|---|---|---|
| 4 metric cards | `total_jobs`, `remote_vs_onsite`, `avg_salary` | Static HTML cards |
| Top In-Demand Skills | `top_skills` | Altair horizontal bar (blue, `#1d4ed8`) |
| Salary Distribution | `salary_distribution` | Altair vertical bar (green, `#059669`) |
| Top US Hiring Locations | `jobs_by_location` | Altair horizontal bar (purple, `#7c3aed`) |

The analytics cache is automatically invalidated after a successful Refresh Jobs call — `app.state.analytics_cache.clear()` runs inside the `if new_jobs > 0` block in `jobs.py:248`. The next analytics request recomputes from the full DB, so new jobs appear alongside the existing Kaggle dataset. If all fetched jobs were duplicates (Bloom Filter deduplicated), the cache is left intact.

## 7. Shutdown

The lifespan context manager logs `"Shutting down."` — no cleanup tasks are currently registered beyond that. SQLite connections are closed per-request (context manager in `get_connection()`).
