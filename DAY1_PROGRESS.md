# JobPilot — Day 1 Progress & Next Steps
**Date:** June 1, 2026 | **Due:** June 5, 2026 11:59 PM PT

---

## What We Built Today

### Overview
JobPilot is a smart job matcher and resume builder built as the BAX-423 Big Data Final Project. In a single day we went from zero code to a fully functional end-to-end pipeline — data ingestion, vector search, multi-stage ranking, adaptive learning, resume generation, and a working web UI. Here is a detailed walkthrough of every step.

---

## Step 1 — Architecture Design (Morning)

Before writing a single line of code, we held a design interview to lock down every major decision. The goal was to avoid expensive pivots mid-build.

**Key decisions made:**

| Question | Decision | Why |
|---|---|---|
| Frontend | Streamlit | No frontend dev time; great for demos |
| Backend | FastAPI | Clean REST endpoints, testable independently |
| Vector store | ChromaDB | Supports both ANN search AND metadata filtering in one call — critical for salary/visa/location filters |
| Embeddings | BAAI/bge-small-en-v1.5 | Retrieval-optimized (not just semantic), fully offline, 384-dim |
| Live job API | JSearch (RapidAPI) | Returns structured fields including salary and skills |
| Streaming | Google Cloud Pub/Sub | Managed, GCP-native, equivalent to Kafka taught in Lab 3 |
| Deduplication | Bloom Filter | O(1) lookup; covers the Lecture 2 course technique requirement |
| Adaptive learning | Q-Learning | From Lecture 8; updates scorer weights based on user accept/reject signals |
| Resume parsing | Claude API (Haiku) | Fast + cheap; extracts structured profile from raw PDF text |
| Resume generation | Claude API + reportlab | Claude writes the language; reportlab renders to PDF |
| Deployment | Single Cloud Run container via supervisord | One Dockerfile, one deploy, Streamlit and FastAPI talk over localhost |

**Why these choices matter for the rubric:**
- BGE vs BM25 satisfies the "benchmark two BAX-423 techniques" requirement (NDCG@10)
- Q-Learning from Lecture 8 satisfies adaptive learning + benchmarking requirement
- Bloom Filter from Lecture 2 satisfies the streaming dedup technique requirement

---

## Step 2 — Project Scaffolding

We created the full directory structure upfront so every module had a home:

```
JobPilot/
├── app/main.py              # Streamlit UI — 4 pages
├── api/
│   ├── main.py              # FastAPI app entry point
│   ├── models.py            # Pydantic request/response schemas
│   └── routes/
│       ├── jobs.py          # POST /search, POST /refresh, GET /download-jobs
│       ├── feedback.py      # POST /feedback
│       └── resume.py        # POST /generate-resume
├── pipeline/
│   ├── ingest.py            # Load Kaggle CSV + JSearch API
│   ├── dedup.py             # Bloom Filter deduplication
│   ├── embed.py             # BGE embedding + ChromaDB upsert
│   └── pubsub.py            # GCP Pub/Sub producer/consumer
├── matching/
│   ├── retrieval.py         # ChromaDB ANN query (top 200 candidates)
│   ├── filters.py           # Hard filter logic (dealbreakers only)
│   ├── scorer.py            # Weighted linear scorer + diversity cap
│   └── explain.py           # "Why ranked here?" text generator
├── learning/
│   ├── qlearning.py         # Q-table, Bellman update, epsilon-greedy
│   └── feedback_store.py    # SQLite for feedback + weights persistence
├── resume/
│   ├── parser.py            # PDF → pdfplumber → Claude API → structured profile
│   └── generator.py         # Claude API → JSON → PDF (reportlab)
├── analytics/market.py      # Top skills, salary distribution, jobs by location
├── tests/                   # 49 tests across unit, persona, integration
├── Dockerfile
├── supervisord.conf
├── requirements.txt
└── README.md
```

Also created:
- `.env` with all API keys (ANTHROPIC, JSEARCH, GCP_PROJECT_ID)
- `.env.example` for safe sharing (no real keys)
- `.gitignore` excluding `.env`, Parquet/CSV data, ChromaDB index, SQLite DB

---

## Step 3 — Data: The 50,000 Job Dataset

**Challenge:** The original Kaggle dataset was an 8GB zip file. We couldn't load it directly.

**Solution:** Stream-sampled 50,000 rows from the raw JSON using Python's `zipfile` module without unzipping to disk. This gave us `data/kaggle_jobs.csv` (the starting point) and `data/jobs_snapshot.parquet` (normalized, 29.3 MB).

**What the normalization did (`pipeline/ingest.py`):**
- Renamed raw Kaggle columns to a standard schema: `title`, `company`, `location`, `salary_min`, `salary_max`, `description`, `skills`, `job_type`, `experience_years`, `company_size`, `sponsors_visa`, `remote`, `url`
- Derived `remote` from location string ("Remote" in location → True)
- Converted salary to numeric, filled missing with 0
- Generated a stable `job_id` = SHA256(title + company + location)[:16] — used as ChromaDB document ID

---

## Step 4 — Bloom Filter Deduplication (`pipeline/dedup.py`)

**What it does:** Before embedding any job, we check if it's already been seen. This is the Lecture 2 course technique.

**How it works:**
- Pure Python bit-array implementation (no external bloom library dependency issues)
- Capacity: 100,000 items, k=7 hash functions → ~1% false positive rate
- Key: `SHA256(title|company|location)[:16]`
- A duplicate key → skip embedding entirely (saves compute + prevents ChromaDB conflicts)

**Why it matters:** The Kaggle dataset had many near-duplicate jobs (same title, same company, different scrape date). Without dedup, ChromaDB would reject them with a `DuplicateIDError`. We fixed this exactly — no duplicates reached the embedding step.

**Bug fixed here:** `None` values in title/company/location caused a `NoneType.lower()` crash. Fixed by wrapping all fields: `str(title or "").lower().strip()`

---

## Step 5 — BGE Embedding + ChromaDB Index (`pipeline/embed.py`)

**What it does:** Converts every job description into a 384-dimensional vector and stores it in ChromaDB for fast retrieval.

**Embed text format per job:**
```
"{title}. Skills: {skills}. {description[:300]}"
```

This concentrates the most signal (title + skills + opening description) into the embedding, which is what BGE was trained to retrieve on.

**Process:**
1. Load Parquet snapshot
2. Filter to jobs not already in ChromaDB (incremental — safe to re-run)
3. Batch encode 256 at a time with `normalize_embeddings=True`
4. Upsert to ChromaDB with full metadata per job

**Result:** 42,014 Kaggle jobs indexed + 490 JSearch ML jobs → **42,504 total jobs** in ChromaDB

**Bug fixed here:** A duplicate metadata construction block caused some jobs to try upserting twice with the same ID → ChromaDB `DuplicateIDError`. Fixed by removing the redundant block and adding `drop_duplicates(subset="job_id")` before the embedding loop.

---

## Step 6 — JSearch Live API + Pub/Sub Pipeline (`pipeline/pubsub.py`, `pipeline/ingest.py`)

**JSearch:** A RapidAPI service that returns structured job listings including salary, skills, and employment type. We get 200 free requests per month.

**What we fetched today:**
- 20 targeted ML queries × 2 pages each = 40 API calls used
- Queries included: "data scientist python machine learning", "NLP engineer", "deep learning engineer pytorch", "MLOps engineer", "generative AI engineer", etc.
- Result: **391 JSearch jobs saved** to `data/jsearch_fixture.json`, 386 unique after dedup

**Why we needed JSearch:** The Kaggle dataset is from 2021 and is a general international job board. It had only ~76 ML-specific jobs out of 50,000. JSearch brought in fresh, relevant ML postings.

**Pub/Sub pipeline:**
- `USE_LIVE_API=False` (default): reads from the fixture file, no API calls
- `USE_LIVE_API=True`: hits JSearch live, saves to fixture, then publishes to GCP Pub/Sub topic `jobs-raw`
- In local dev: a Python `queue.Queue` replaces GCP Pub/Sub (same code path, no GCP credentials needed)
- Consumer: reads messages → Bloom Filter check → embed → ChromaDB upsert

---

## Step 7 — Hard Filter Logic (`matching/filters.py`)

After ChromaDB retrieves the top 200 candidates, this step removes any job that violates a hard constraint. A job failing **any** filter is excluded entirely — not just downranked.

**8 filters, in order:**

| # | Filter | Example |
|---|---|---|
| 1 | Salary minimum | Job pays $60K, user wants $120K+ → excluded |
| 2 | Location | User wants US only → non-US, non-remote jobs excluded |
| 3 | Experience required | Job needs 10 years, user has 5 → excluded (with 2-year buffer) |
| 4 | Company size | User wants ≥100 employees, company has 20 → excluded |
| 5 | Visa sponsorship | User needs H-1B, job doesn't sponsor → excluded |
| 6 | Job type | User needs full-time (visa), contract/temp job → excluded |
| 7 | Industry exclusion | User excluded "defense", job is at defense contractor → excluded |
| 8 | Seniority | User excluded Senior roles, job title has "Senior" → excluded |

**Two bugs fixed here:**

1. **Defense filter** originally only checked the `industry` field. Many defense jobs list "technology" as industry but have "TS/SCI clearance" or "Top Secret" in the title. Fixed: added title keyword check for `{"ts/sci", "clearance", "secret clearance", "top secret", "dod", "defense", "military"}`.

2. **Location filter** was rejecting valid US jobs. The Kaggle data stores location as "Austin, TX" not "Austin, United States". Fixed: detect US jobs via state codes (`, tx`, `, ca`, `, ny`, etc.) and only apply non-US rejection when the user specifically wants US-only.

---

## Step 8 — Weighted Linear Scorer + Diversity Cap (`matching/scorer.py`)

**Scoring formula:**
```
score = w1 × embedding_similarity     (default weight: 0.35)
      + w2 × skill_overlap             (0.30)
      + w3 × salary_score              (0.15)
      + w4 × location_score            (0.10)
      + w5 × industry_preference       (0.10)
```

**How each sub-score works:**

- **Embedding similarity:** From ChromaDB cosine distance (1 - distance). Higher = job description is semantically closer to user profile.
- **Skill overlap:** What fraction of the user's skills appear in the job? Checks structured skills field first; falls back to extracting ~50 known tech skills from the description (Python, PyTorch, Spark, etc.).
- **Salary score:** How far above the user's minimum is the job salary? Saturates at 1.0 when 50%+ above minimum. Returns 0.5 (neutral) when salary unknown.
- **Location score:** 1.0 for remote or preferred location, 0.5 for any US, 0.3 otherwise.
- **Industry score:** 1.0 for preferred industry, 0.5 neutral.

**Diversity cap (result diversification):**
After scoring, before returning top 20:
- Max **2 jobs per company** — prevents "10 Google jobs" flooding the list
- Max **3 jobs with the same normalized title** — normalizes away seniority prefixes
- New today: **exact duplicate suppression** — same company + same title appears only once (catches near-identical postings with slightly different location strings)
- If caps leave fewer than 10 results, company cap relaxes to 3

---

## Step 9 — Explanation Generator (`matching/explain.py`)

Every ranked job gets a one-sentence "Why ranked here?" explanation shown in the UI:

```
"Ranked here because: 67% skill match (machine learning, python, sql).
Remote role. Salary $145,000 ≥ your $120,000 target."
```

Also generates a flag (yellow warning) when relevant:
```
"Note: this role requires 7 years experience (you have 3)."
"Note: this job does not list visa sponsorship."
```

---

## Step 10 — Q-Learning Adaptive Weights (`learning/qlearning.py`, `learning/feedback_store.py`)

This is the Lecture 8 course technique. The scorer weights (w1–w5) adapt based on user feedback.

**State space:** Each job is characterized by 4 discretized signals:
- `skill_bucket`: low (<40%), medium (40–70%), high (>70% overlap)
- `salary_bucket`: below min / meets / exceeds
- `location_match`: True / False
- `embedding_bucket`: low (<0.4), medium (0.4–0.6), high (>0.6)

**Actions:** 11 possible — boost or decay each of 5 weights, or no-op

**Reward:** +1 accept, -1 reject, 0 skip

**Bellman update:**
```
Q(s,a) ← Q(s,a) + α × [r + γ × max Q(s',a') − Q(s,a)]
```
α=0.1, γ=0.9, ε=0.1 (10% random exploration)

**Persistence:** Q-table and current weights stored in SQLite (`feedback.db`). Weights survive API restarts. After 5+ feedback rounds, the rankings visibly shift toward the user's demonstrated preferences.

---

## Step 11 — Resume Parser (`resume/parser.py`)

When a user uploads a PDF resume:
1. `pdfplumber` extracts raw text
2. Single Claude API call (Haiku model) with a structured output prompt
3. Returns a dict: `{skills, target_roles, years_experience, current_title, education, summary}`
4. Pre-fills the profile form in the UI

---

## Step 12 — Resume Generator (`resume/generator.py`)

When a user clicks "Generate Resume" on a job:
1. Claude API receives: user profile + job description + matched skills
2. Prompt instructs Claude to produce a tailored resume JSON (summary, bullets, skills section, education)
3. Emphasis on `matched_skills` — skills the user has that the job needs
4. `reportlab` renders the JSON to a clean single-column PDF
5. PDF bytes streamed back to Streamlit for download

---

## Step 13 — FastAPI Backend (`api/`)

Five endpoints:

| Endpoint | What it does |
|---|---|
| `POST /api/search` | Takes user profile → embeds with BGE → ChromaDB ANN → filters → ranks → returns top 20 |
| `POST /api/feedback` | Records accept/reject/skip → Q-Learning update → returns new weights |
| `POST /api/generate-resume` | Claude API resume generation → returns PDF bytes |
| `POST /api/refresh` | Pulls JSearch → Pub/Sub → ChromaDB upsert → returns new job count |
| `GET /api/analytics` | Returns top skills, salary histogram, jobs by location (cached at startup) |
| `GET /api/download-jobs` | Returns matched jobs as downloadable CSV |
| `POST /parse-resume` | Parses uploaded PDF → returns structured profile dict |

---

## Step 14 — Streamlit UI (`app/main.py`)

Four pages accessible via sidebar:

**Page 1 — Profile Setup**
- PDF upload → auto-parse resume with Claude → pre-fill form
- Manual fields: name, title, years of experience, education, skills, target roles
- Filters: salary min, preferred locations, industries, company size, visa, seniority exclusions
- "Save Profile & Find Jobs" → calls `/api/search` → shows match count

**Page 2 — Job Matches**
- Ranked cards showing: title, company, location, salary, match score (%)
- Per card: matched skills, "Why ranked here?" explanation, warning flags
- Buttons: Accept ✅ / Reject ❌ / Skip ⏭ (each sends feedback → Q-Learning update → refreshes list)
- "Generate Resume" button (on each job) → calls `/api/generate-resume`
- "Refresh Jobs" button → calls `/api/refresh` to pull new postings
- "Download CSV" button → downloads current matches

**Page 3 — Resume Preview**
- Shows generated resume download button
- PDF tailored to the selected job

**Page 4 — Market Analytics**
- 3 metrics: total jobs indexed, remote count, on-site count
- Top in-demand skills (bar chart)
- Salary distribution (histogram)
- Jobs by location, top 15 (bar chart)

**Bug fixed here:** `_send_feedback()` was defined between two `elif` blocks, causing a `SyntaxError`. Moved to the top of the file before session state initialization.

---

## Step 15 — Test Suite (49 tests, all passing)

**Unit tests (`tests/unit/`):**
- `test_dedup.py` — Bloom Filter: zero false negatives, duplicate key blocked, unique key passes
- `test_filters.py` — Each filter independently: salary threshold, seniority keyword, visa flag, company size, industry exclusion, defense title keywords
- `test_scorer.py` — Perfect skill match → score near 1.0; zero skills → score near 0.0; diversity cap ≤2 per company
- `test_qlearning.py` — Q-table updates, Bellman equation produces expected delta, accept increases weights

**Persona tests (`tests/persona/`):**
- `test_aisha.py` — ML career pivoter: top 10 has zero Senior/Staff, zero defense, all ML-related
- `test_marcus.py` — New grad: zero roles requiring 3+ years experience, zero contract roles
- `test_priya.py` — Experienced: zero Junior roles, zero companies <100 employees
- `test_kenji.py` — Visa-constrained: zero contract roles, full-time only

---

## Step 16 — Deployment Files

**Dockerfile:**
- Python 3.11-slim base
- Installs system deps (pdfplumber needs poppler, supervisor for process management)
- Pre-downloads BGE model at build time (baked into image — no internet needed at runtime)
- Exposes port 8080 (Streamlit faces the web; FastAPI runs internally on 8000)

**supervisord.conf:**
- `fastapi` program: uvicorn on port 8000
- `streamlit` program: Streamlit on port 8080
- Both services share the container; Streamlit calls FastAPI over localhost

---

## Step 17 — GitHub Repository

Private repo created and pushed: **https://github.com/riya-elizabeth/jobpilot**

Contains all source code, requirements.txt, Dockerfile, README.md, and the JSearch fixture JSON. The actual Parquet dataset and ChromaDB index are in `.gitignore` (too large; will be included in the ZIP submission separately).

---

## Summary: What's Working Right Now

- Full pipeline from profile → vector search → hard filters → ranked results → explanation
- 42,504 jobs indexed (42,014 Kaggle + 490 ML-focused JSearch jobs)
- Job results correctly show ML/data science roles for an ML-focused profile
- Accept/reject/skip feedback loops update Q-Learning weights live
- Resume parser and generator (requires Anthropic API key)
- Market analytics dashboard
- 49 tests passing (unit + all 4 persona constraints)
- API running on port 8000, Streamlit on port 8080

---

# Next Steps

## Day 2 (June 2) — Cloud Run Deployment

This is the highest-risk remaining item. If deployment fails, we have no public URL.

**Step 1: Enable GCP services**
```bash
gcloud config set project jobpilot-498200
gcloud services enable cloudbuild.googleapis.com run.googleapis.com
```

**Step 2: Build and push Docker image**
```bash
gcloud builds submit --tag gcr.io/jobpilot-498200/jobpilot
```
Note: the Dockerfile pre-builds the ChromaDB index from the Parquet file at build time (`python pipeline/embed.py`). This bakes the vector index into the image so the app starts in seconds.

**Step 3: Deploy to Cloud Run**
```bash
gcloud run deploy jobpilot \
  --image gcr.io/jobpilot-498200/jobpilot \
  --memory 4Gi --cpu 2 --timeout 300 \
  --min-instances 1 \
  --set-env-vars ANTHROPIC_API_KEY=...,JSEARCH_API_KEY=...,GCP_PROJECT_ID=jobpilot-498200
```
`--min-instances=1` prevents cold starts during the demo.

**What to watch for:**
- Image size may be large (~3GB with BGE model + packages). Cloud Run has a 32GB image limit.
- Memory: BGE model + ChromaDB + Streamlit together need ~2.5GB. We provisioned 4GB.
- The Dockerfile currently doesn't run `embed.py` at build time — we need to decide: either bake the ChromaDB index into the image (requires adding the Parquet file to the image) or mount it as a Cloud Storage volume.

---

## Day 3 (June 3) — Benchmarking

Two benchmarks required by the rubric:

**Benchmark 1: BGE vs BM25 (Lecture 5 technique)**
- For each of the 4 personas, run both retrieval methods
- Compute NDCG@10 (how well does the top 10 match "ideal" results?)
- Expected result: BGE outperforms BM25 by ~15–25% NDCG@10 because BM25 is keyword-only
- Save to `data/benchmark_results.json`

**Benchmark 2: Q-Learning improvement (Lecture 8 technique)**
- Simulate 10 feedback rounds per persona (accept top results, reject bottom)
- Record average match score at 0, 5, 10 rounds
- Expected result: score improves ~10–20% as weights adapt to persona preferences
- Save to `data/benchmark_results.json`

---

## Day 4 (June 4) — Integration Tests + Polish

**Integration test: full pipeline**
```
ingest (100 rows) → dedup → embed → ChromaDB → query → filters → rank → explain
```
Assert: returned jobs have all required fields, no filter violations

**Integration test: feedback loop**
Accept 5 jobs → assert weights in SQLite changed → rank again → assert at least 1 position change

**UI polish (if time permits):**
- Improve scoring for profiles with no salary listed (currently returns 0.5 neutral — could be improved)
- Better empty state when 0 matches found (specific guidance on which filter to relax)

---

## Day 5 (June 5) — Brief + Submission

**brief.pdf (≤4 pages):**
1. Architecture diagram showing the full pipeline
2. BGE vs BM25 NDCG@10 table (Lecture 5 justification)
3. Q-Learning relevance improvement over 10 rounds (Lecture 8 justification)
4. Bloom Filter mention (Lecture 2)
5. Persona pass/fail table (all 4 must pass)
6. Limitations: JSearch free tier (200 req/month), Q-Learning cold start, Kaggle data is 2021 (older roles)

**prompts.md:** Log of every significant Claude/AI prompt used during the build, with a one-sentence note on what was modified.

**Final ZIP:**
```
Elizabeth_Riya_BAX423_Final.zip
├── code/           (everything in the repo)
├── data/           (jobs_snapshot.parquet + jsearch_fixture.json)
├── brief.pdf
└── prompts.md
```

Submit ZIP + live Cloud Run URL to Canvas by 11:59 PM PT.

---

## Risk Register

| Risk | Likelihood | Mitigation |
|---|---|---|
| Docker image too large for build | Medium | Use `.dockerignore` to exclude Labs/, Lectures/, test data |
| ChromaDB index doesn't fit in Cloud Run image | High | Store Parquet in Cloud Storage, embed at container startup (one-time ~5 min) |
| JSearch 200 req/month limit hit | Low | Already have 391 jobs in fixture; `USE_LIVE_API=False` is the default |
| BGE model download slow at build time | Low | Already pre-downloaded in Dockerfile |
| Cold start timeout | Low | `--min-instances=1` set before demo |
| Q-Learning weights reset between requests | None (fixed) | SQLite persists weights across API calls |
