# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**JobPilot** — Option B of the BAX-423 Big Data Final Project (UC Davis GSM, Spring 2026).
A smart job matcher & resume builder: ingest job postings, match them to a user profile, rank best fits, and generate a tailored resume for any selected role.

**Due:** Friday, June 5, 2026 · 11:59 PM PT
**Demo:** Saturday, June 6 (10-min live 1:1 walkthrough of the hosted app)

---

## Required Pipeline

```
Ingestion → Deduplication → Embedding-based Retrieval →
Multi-stage Ranking (filters + scorer + re-rank) →
Adaptive Learning → Tailored Resume Generation
```

## 6 Core Capabilities (missing any one caps score at 60/100)

1. Job ingestion from Kaggle dataset + Adzuna or JSearch (RapidAPI) APIs
2. Deduplication of postings
3. Embedding-based retrieval and matching to user profile
4. Multi-stage ranking (hard filters → scorer → re-rank)
5. Adaptive learning (must integrate ≥2 BAX-423 course techniques and benchmark their impact)
6. Tailored resume generation per selected job + "why ranked here" explanations + batch market analytics dashboard

## Data Requirements

- 20,000–50,000 job postings assembled from Kaggle + live APIs
- **Offline snapshot required** in `data/` so graders can run without API access
- Dataset must be included in final ZIP submission

## Test Personas (must pass all 4; include pass/fail table in brief.pdf)

1. Career pivoter
2. New grad
3. Experienced / niche constraints
4. International / visa-constrained

## Submission Format

```
LastName_FirstName_BAX423_Final.zip
├── code/          # all source code
├── data/          # dataset + offline snapshot
├── brief.pdf      # ≤4 pages
└── prompts.md     # key AI-assisted prompts used
```
Plus a live hosted app URL.

## Rubric Weights

| Dimension | Points |
|---|---|
| Data Pipeline | 15 |
| Matching & Ranking Quality | 20 |
| Adaptive Learning & Course Techniques | 15 |
| Hosting & Deployment | 20 |
| Technical Brief & Live 1:1 Demo | 30 |

## Tech Stack (finalized)

| Layer | Technology | Why |
|---|---|---|
| Frontend | Streamlit | No frontend dev time needed |
| Backend API | FastAPI | Clean pipeline endpoints, independently testable |
| Deployment | Single Cloud Run container (supervisord) | One Dockerfile, one deploy, localhost comms |
| Vector store | ChromaDB (embedded) | Metadata filtering during ANN search — critical for hard filters |
| Offline snapshot | Parquet / CSV | Required by rubric; source for CSV download |
| Feedback store | SQLite | Frequent small writes for Q-Learning |
| Embeddings | `BAAI/bge-small-en-v1.5` | Retrieval-optimized, free, fully offline |
| Live job API | JSearch (RapidAPI) | Returns structured skills field |
| Streaming | Google Cloud Pub/Sub | Managed, GCP-native, equivalent to Kafka (L3) |
| Deduplication | Bloom Filter | O(1) streaming-layer dedup (Lecture 2) |
| Adaptive learning | Q-Learning | From Lecture 8, benchmarkable |
| Resume generation | Claude API (LLM) | Pipeline decides content, LLM writes language |

## Development Commands

```bash
pip install -r requirements.txt
streamlit run app/main.py                     # frontend dev
uvicorn api.main:app --reload --port 8000     # backend dev
python pipeline/ingest.py                     # run ingestion (offline)
python pipeline/embed.py                      # build ChromaDB + FAISS index
pytest                                        # run tests
docker build -t jobpilot . && docker run -p 8080:8080 jobpilot  # local container test
```

## Architecture

```
PDF Resume → LLM parsing → structured profile → BGE embed
                                                      ↓
JSearch API → Pub/Sub → Bloom Filter dedup → BGE embed → ChromaDB
Kaggle CSV  ↗                                               ↓
                                              ChromaDB ANN (top 200)
                                                      ↓
                                              Hard filters (salary/location/visa/etc)
                                                      ↓
                                              Weighted linear scorer
                                                      ↓
                                              Q-Learning re-rank (SQLite feedback)
                                                      ↓
                                              Top 20 → UI (Streamlit)
                                                      ↓
                                         Generate Resume (Claude API → PDF)
```

## Key Config

```python
USE_LIVE_API = False  # True only for demo — preserves JSearch 200 req/month free tier
```

Runtime secrets (Cloud Run env vars, never in code):
- `ANTHROPIC_API_KEY`
- `JSEARCH_API_KEY` (RapidAPI)

Cloud Run: 4GB RAM, 2 vCPU, timeout 300s, **min-instances=1** (set day before submission to prevent cold starts).

## BAX-423 Techniques (benchmarked)

1. **Embeddings (Lecture 5):** BGE vs BM25 baseline — metric: NDCG@10 on 4 personas
2. **Q-Learning (Lecture 8):** relevance score at 0/5/10 feedback rounds
3. **Bloom Filter (Lecture 2):** streaming deduplication — mention in brief

## Key Constraints

- App must be deployed to a **live public URL** before the deadline
- Code that does not run scores **0** on rubric dimensions 1–4
- Always keep `README.md` up to date with setup and run instructions
- Log key AI prompts used during development into `prompts.md`
