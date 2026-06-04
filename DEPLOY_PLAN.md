# Deployment Plan — JobPilot on Google Cloud Run

Two Cloud Run services (backend + frontend), images built by Cloud Build and stored in Artifact Registry, API keys in Secret Manager.

---

## Context

- Two working Dockerfiles: `backend/Dockerfile` (FastAPI, port 8000) and `app/Dockerfile` (Streamlit, port 8501)
- `docker-compose.yml` wires them locally; frontend reads `API_BASE` env var (`app/main.py:13`)
- gcloud project: `jobpilot-498200`, account: `relizabeth@ucdavis.edu`
- Rubric requires a **live public URL** before 2026-06-05 23:59 PT

Graders use only the **frontend URL**. Frontend's `API_BASE` points at the backend service URL.

### Findings from repo exploration

- `backend/data/` is 7.5 GB on disk, but `backend/.dockerignore` already excludes `archive (4).zip` (7.4 GB) and `kaggle_jobs.csv` (59 MB). Build context will be ~30 MB.
- `backend/.dockerignore` currently also excludes **`chroma_db/`** — fine for local (mounted as a docker-compose volume) but **broken for Cloud Run** because the embedded ChromaDB index (384 MB) is required at runtime and there is no volume. → Must remove `chroma_db/` from `.dockerignore` so the index is baked into the image.
- `feedback.db` (SQLite Q-Learning state) will reset on every cold start / new revision because Cloud Run's filesystem is ephemeral. Acceptable for the live 1:1 demo (single session). Document as a known limitation in `brief.pdf`.
- BGE model is already baked into both images via `RUN python -c ...SentenceTransformer(...)` — no internet needed at runtime.
- Backend image will be ~1.5–2 GB (torch + sentence-transformers + chroma_db). Cloud Run allows up to 10 GB; cold start ~30–60 s.

---

## Step 1 — One-time GCP setup (idempotent)

```bash
PROJECT=jobpilot-498200
REGION=us-central1
REPO=jobpilot

gcloud config set project $PROJECT
gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  secretmanager.googleapis.com

gcloud artifacts repositories create $REPO \
  --repository-format=docker --location=$REGION \
  --description="JobPilot images" || true
```

## Step 2 — Create secrets

```bash
printf '%s' "$ANTHROPIC_API_KEY" | gcloud secrets create anthropic-api-key --data-file=-
printf '%s' "$JSEARCH_API_KEY"   | gcloud secrets create jsearch-api-key   --data-file=-

PROJECT_NUMBER=$(gcloud projects describe $PROJECT --format='value(projectNumber)')
SA=${PROJECT_NUMBER}-compute@developer.gserviceaccount.com
for s in anthropic-api-key jsearch-api-key; do
  gcloud secrets add-iam-policy-binding $s \
    --member="serviceAccount:$SA" --role=roles/secretmanager.secretAccessor
done
```

## Step 3 — Tiny config edits (the only file changes)

- **`backend/.dockerignore`** — remove the `chroma_db/` line so the embedded index gets baked into the image.
- **`backend/Dockerfile`** — bind to Cloud Run's `$PORT` (defaults to 8080):
  ```dockerfile
  EXPOSE 8080
  CMD ["sh","-c","uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080}"]
  ```
- **`app/Dockerfile`** — same shape:
  ```dockerfile
  EXPOSE 8080
  CMD ["sh","-c","streamlit run main.py --server.port=${PORT:-8080} --server.address=0.0.0.0 --server.headless=true"]
  ```
- `app/main.py:13` — no change needed; `API_BASE` is already env-driven.

## Step 4 — Build & push images (Cloud Build)

From repo root:

```bash
gcloud builds submit ./backend \
  --tag $REGION-docker.pkg.dev/$PROJECT/$REPO/backend:v1
# 8–15 min (torch + BGE bake)

gcloud builds submit ./app \
  --tag $REGION-docker.pkg.dev/$PROJECT/$REPO/frontend:v1
# ~2 min
```

## Step 5 — Deploy backend first (need its URL for the frontend)

```bash
gcloud run deploy jobpilot-backend \
  --image $REGION-docker.pkg.dev/$PROJECT/$REPO/backend:v1 \
  --region $REGION --platform managed \
  --allow-unauthenticated \
  --memory 4Gi --cpu 2 \
  --timeout 300 \
  --min-instances 0 --max-instances 2 \
  --set-secrets ANTHROPIC_API_KEY=anthropic-api-key:latest,JSEARCH_API_KEY=jsearch-api-key:latest \
  --set-env-vars USE_LIVE_API=false

BACKEND_URL=$(gcloud run services describe jobpilot-backend --region $REGION --format='value(status.url)')
echo "$BACKEND_URL"
```

Keep `min-instances=0` during dev to save credits; flip to **1 the day before the demo** (per CLAUDE.md) to eliminate cold starts.

## Step 6 — Deploy frontend pointing at backend

```bash
gcloud run deploy jobpilot-frontend \
  --image $REGION-docker.pkg.dev/$PROJECT/$REPO/frontend:v1 \
  --region $REGION --platform managed \
  --allow-unauthenticated \
  --memory 1Gi --cpu 1 \
  --timeout 300 \
  --min-instances 0 --max-instances 2 \
  --set-env-vars API_BASE=${BACKEND_URL}/api

FRONTEND_URL=$(gcloud run services describe jobpilot-frontend --region $REGION --format='value(status.url)')
echo "Grader URL: $FRONTEND_URL"
```

## Step 7 — Pre-demo checklist (2026-06-04)

- `gcloud run services update jobpilot-backend  --region $REGION --min-instances 1`
- `gcloud run services update jobpilot-frontend --region $REGION --min-instances 1`
- Run all 4 personas end-to-end on the live URL
- Paste `FRONTEND_URL` into `README.md` and `brief.pdf`

---

## Verification

1. `curl $BACKEND_URL/docs` returns 200 (FastAPI swagger)
2. `curl -X POST $BACKEND_URL/api/search -d '{"profile":{...},"top_n":5}'` returns ranked jobs
3. Open `$FRONTEND_URL` → upload resume PDF → rankings render → "Generate Resume" calls Claude → "Refresh jobs" returns the cached snapshot with `USE_LIVE_API=false`
4. All 4 personas (pivoter, new grad, niche, visa-constrained) → record pass/fail for `brief.pdf` table
5. `gcloud run services logs read jobpilot-backend --region $REGION --limit 50` shows no tracebacks

---

## Out of scope (intentionally)

- Persisting `feedback.db` across revisions (would need GCS+gcsfuse or Cloud SQL — too risky 2 days from deadline; demo works within a single session)
- Pub/Sub streaming ingestion path (already documented; not on the deploy critical path)
- Custom domain / TLS (the `*.run.app` URL is HTTPS-by-default and acceptable for the rubric)
- CI/CD — manual `gcloud builds submit` is fine for one submission
