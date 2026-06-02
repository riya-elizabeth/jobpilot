# JobPilot — Smart Job Matcher & Resume Builder

BAX-423 Big Data Final Project · UC Davis GSM · Spring 2026

## What it does

1. **Ingests** jobs from a Kaggle dataset (50k rows) + JSearch API (live or fixture)
2. **Deduplicates** with a Bloom Filter (Lecture 2)
3. **Embeds** job text with BGE-small-en-v1.5 and stores in ChromaDB
4. **Retrieves** top-200 candidates via ANN vector search, then applies hard filters (salary, location, visa, seniority, industry)
5. **Ranks** with a weighted linear scorer; weights adapt via Q-Learning (Lecture 8) from user feedback
6. **Generates** a tailored resume PDF via Claude API + reportlab
7. **Analytics** dashboard: top skills, salary distribution, jobs by location

## Quick start (local)

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set up environment
cp .env.example .env
# Fill in ANTHROPIC_API_KEY, JSEARCH_API_KEY, GCP_PROJECT_ID

# 3. Build ChromaDB index (one-time, ~5 min)
PYTHONPATH=. python pipeline/embed.py

# 4. Start API (port 8000) and UI (port 8080) in separate terminals
PYTHONPATH=. uvicorn api.main:app --port 8000
PYTHONPATH=. streamlit run app/main.py --server.port 8080
```

Open http://localhost:8080

## Running tests

```bash
PYTHONPATH=. pytest tests/unit/ -v          # unit tests (no external deps)
PYTHONPATH=. pytest tests/persona/ -v       # persona pass/fail tests
PYTHONPATH=. pytest tests/ -v               # all tests
```

## Docker / Cloud Run

```bash
docker build -t jobpilot .
docker run -p 8080:8080 \
  -e ANTHROPIC_API_KEY=... \
  -e JSEARCH_API_KEY=... \
  jobpilot
```

Cloud Run deployment:
```bash
gcloud builds submit --tag gcr.io/PROJECT_ID/jobpilot
gcloud run deploy jobpilot \
  --image gcr.io/PROJECT_ID/jobpilot \
  --memory 4Gi --cpu 2 --timeout 300 \
  --min-instances 1 \
  --set-env-vars ANTHROPIC_API_KEY=...,JSEARCH_API_KEY=...
```

## Architecture

```
Kaggle CSV ──┐
JSearch API ──┼─► ingest.py ─► Bloom Filter dedup ─► embed.py (BGE) ─► ChromaDB
Pub/Sub ─────┘

User Profile ─► /api/search ─► ANN retrieval (top 200)
                              ─► Hard filters (salary/visa/location/seniority)
                              ─► Weighted scorer + Q-Learning weights
                              ─► Diversity cap (max 2/company, max 3/title)
                              ─► Top 20 results + explanations

Feedback (accept/reject/skip) ─► SQLite ─► Q-Learning weight update
```

## Key design choices

| Technique | Why |
|---|---|
| BGE-small-en-v1.5 | Retrieval-optimized, runs offline, 384-dim |
| ChromaDB | Vector + metadata in one store; metadata filters on salary/location/visa |
| Bloom Filter | O(1) exact-duplicate check before expensive embedding |
| Q-Learning | Lecture 8 pattern; adapts scorer weights from accept/reject signals |
| BM25 baseline | Benchmarked against BGE for NDCG@10 in brief.pdf |
| Claude haiku | Fast + cheap for resume parsing and generation |
| Pub/Sub | Live ingestion pipeline; local queue emulation in dev |
