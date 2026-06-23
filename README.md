# JobPilot

**Smart job matching and tailored resume generation** — built on a full big-data pipeline that ingests, deduplicates, embeds, and ranks job postings before producing a job-specific resume PDF.

Live demo: [jobpilot-frontend-\<hash\>-uw.a.run.app](https://jobpilot-frontend-455310278046-uw.a.run.app)

---

## What it does

1. **Ingests** 50k+ job postings from a Kaggle dataset and the JSearch (RapidAPI) live API
2. **Deduplicates** incoming postings with a Bloom Filter — O(1) per record, no DB round-trip
3. **Embeds** job text with `BAAI/bge-small-en-v1.5` and stores vectors in ChromaDB
4. **Retrieves** the top-200 semantic candidates via approximate nearest-neighbor search
5. **Filters** hard constraints: salary floor, location, visa sponsorship, seniority, industry
6. **Ranks** with a weighted linear scorer whose feature weights adapt via Q-Learning from user accept/reject signals
7. **Generates** a tailored resume PDF via LLM, grounded in the matched job's requirements
8. **Explains** each result — why it ranked where it did, which profile attributes matched
9. **Analyzes** the broader market: top skills, salary bands, job volume by location

---

## Architecture

```
Job Sources
───────────
Kaggle CSV  ──┐
JSearch API ──┼──► ingest.py ──► Bloom Filter (dedup) ──► embed.py (BGE) ──► ChromaDB
Pub/Sub     ──┘

Matching Pipeline
─────────────────
User Profile ──► /api/search
                   │
                   ├── ANN retrieval (top 200 from ChromaDB)
                   ├── Hard filters (salary / visa / location / seniority)
                   ├── Weighted linear scorer
                   ├── Q-Learning weight updates (SQLite feedback store)
                   └── Diversity cap (max 2/company, max 3/title)
                        │
                        └── Top 20 results + per-result explanations

Adaptive Learning
─────────────────
User feedback (accept/reject/skip) ──► SQLite ──► Q-Learning ──► updated scorer weights

Resume Generation
─────────────────
Selected job + user profile ──► LLM ──► structured resume ──► reportlab PDF
```

### Tech stack

| Component | Technology | Reason |
|---|---|---|
| Frontend | Streamlit | Zero frontend overhead |
| Backend API | FastAPI | Clean, independently testable pipeline endpoints |
| Deployment | Cloud Run + Docker | Single container via supervisord; cold-start managed with min-instances |
| Vector store | ChromaDB (embedded) | Metadata filters on salary/location/visa at ANN search time |
| Embeddings | `BAAI/bge-small-en-v1.5` | Retrieval-optimized, runs fully offline, 384-dim |
| Deduplication | Bloom Filter | O(1) streaming-layer dedup |
| Adaptive ranking | Q-Learning (SQLite) | Feature weights shift from user accept/reject signals |
| Streaming bus | Google Cloud Pub/Sub | Managed, GCP-native |
| LLM | Anthropic API | Resume generation and profile parsing |
| Offline snapshot | Parquet | Dataset ships with the repo so the app works without live API access |

---

## Repository structure

```
.
├── app/                    # Streamlit frontend
│   └── main.py
├── backend/
│   ├── api/                # FastAPI routes and schemas
│   │   ├── routes/         # jobs, feedback, resume, analytics, scheduler, health
│   │   └── schemas/
│   ├── analytics/          # Market dashboard (top skills, salary, location)
│   ├── db/                 # SQLite helpers
│   ├── learning/           # Q-Learning and feedback store
│   ├── matching/           # Retrieval, hard filters, scorer, explain
│   ├── pipeline/           # Ingest, Bloom Filter dedup, embed, Pub/Sub queue
│   ├── resume/             # PDF parser and LLM generator
│   ├── tests/              # Unit + persona integration tests
│   ├── benchmark.py        # BGE vs BM25 NDCG@10 benchmark
│   └── main.py             # FastAPI app entry point
├── docs/
│   └── lifecycle.md        # Full feature and code-path reference
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── .env.example
```

---

## Local setup

**Prerequisites:** Python 3.11+, Docker (optional)

```bash
# 1. Clone and install
git clone https://github.com/riya-elizabeth/jobpilot.git
cd jobpilot
pip install -r requirements.txt

# 2. Configure environment
cp .env.example .env
# Edit .env — fill in ANTHROPIC_API_KEY and JSEARCH_API_KEY

# 3. Build the ChromaDB vector index (one-time, ~5 min)
PYTHONPATH=. python backend/pipeline/embed.py

# 4. Start backend and frontend in separate terminals
PYTHONPATH=. uvicorn backend.main:app --port 8000
PYTHONPATH=. streamlit run app/main.py --server.port 8080
```

Open [http://localhost:8080](http://localhost:8080)

**Offline mode:** Set `USE_LIVE_API=false` in `.env` to use the bundled JSearch fixture instead of making live API calls.

---

## Docker

```bash
# Build and run locally
docker build -t jobpilot .
docker run -p 8080:8080 \
  -e ANTHROPIC_API_KEY=your_key \
  -e JSEARCH_API_KEY=your_key \
  jobpilot
```

For Cloud Run deployment, see the environment variable table in `.env.example` and the Cloud Run documentation for mounting secrets via Secret Manager.

---

## Tests

```bash
# Unit tests (no external dependencies)
PYTHONPATH=. pytest backend/tests/unit/ -v

# Persona tests (career pivoter, new grad, experienced, international)
PYTHONPATH=. pytest backend/tests/persona/ -v

# Full suite
PYTHONPATH=. pytest backend/tests/ -v
```

The persona tests validate end-to-end matching quality across four distinct user profiles. Results are reported as pass/fail per persona.

---

## Environment variables

See `.env.example` for the full list. Required at runtime:

| Variable | Description |
|---|---|
| `ANTHROPIC_API_KEY` | Anthropic API key for resume generation and parsing |
| `JSEARCH_API_KEY` | RapidAPI key for JSearch live job data |
| `USE_LIVE_API` | `true` for live JSearch calls; `false` uses bundled fixture |
| `GCP_PROJECT_ID` | Google Cloud project (required for Pub/Sub streaming) |

Never commit `.env`. All production secrets are injected via Cloud Run environment variables or Secret Manager.

---

## Benchmarks

`backend/benchmark.py` compares BGE-small embeddings against a BM25 baseline using NDCG@10 across four persona queries. Results are stored in `backend/benchmark_results.json`.

The Q-Learning module is evaluated by tracking ranking quality at 0, 5, and 10 feedback rounds.
