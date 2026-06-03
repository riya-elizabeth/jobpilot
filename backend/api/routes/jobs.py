"""Job search and refresh endpoints."""
import logging
import os
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
import io
import csv

from api.schemas.jobs import SearchRequest, SearchResponse, JobResult
from matching.retrieval import retrieve_bge
from matching.filters import apply_hard_filters
from matching.scorer import rank_jobs
from matching.explain import generate_explanation, generate_flag
from learning.feedback_store import load_weights
from pipeline.embed import embed_query, get_chroma_collection

logger = logging.getLogger(__name__)
router = APIRouter()

# Lazy-loaded shared model (loaded once at first request)
_model = None


def get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer("BAAI/bge-small-en-v1.5")
    return _model


def build_query_text(profile: dict) -> str:
    """Build a query string from the user profile for embedding."""
    target = ", ".join(profile.get("target_roles", []))
    skills = ", ".join(profile.get("skills", []))
    locations = ", ".join(profile.get("locations", []))
    return f"{target}. Skills: {skills}. Location: {locations}."


@router.post("/search", response_model=SearchResponse)
async def search_jobs(request: SearchRequest):
    profile = request.profile.model_dump()

    # Build profile embedding
    query_text = build_query_text(profile)
    model = get_model()
    query_embedding = embed_query(query_text, model)

    # Load current Q-Learning weights
    weights = load_weights()

    # Step 1: ANN retrieval (top 200 candidates)
    candidates = retrieve_bge(query_embedding, n_results=200)
    if not candidates:
        return SearchResponse(jobs=[], total_candidates=0, weights_used=weights)

    # Step 2: Hard filters
    filtered = apply_hard_filters(candidates, profile)

    # Step 3: Score + diversity + rank
    ranked = rank_jobs(filtered, profile, weights=weights, top_n=request.top_n)

    # Step 4: Build response with explanations
    results = []
    for job in ranked:
        explanation = generate_explanation(job, profile)
        flag = generate_flag(job, profile)
        results.append(JobResult(
            job_id=job.get("job_id", ""),
            title=job.get("title", ""),
            company=job.get("company", ""),
            location=job.get("location", ""),
            salary_min=float(job.get("salary_min", 0) or 0),
            salary_max=float(job.get("salary_max", 0) or 0),
            skills=job.get("skills", ""),
            job_type=job.get("job_type", ""),
            remote=bool(job.get("remote", False)),
            url=job.get("url", ""),
            score=job.get("score", 0),
            score_breakdown=job.get("score_breakdown", {}),
            matched_skills=job.get("matched_skills", []),
            explanation=explanation,
            flag=flag,
        ))

    return SearchResponse(
        jobs=results,
        total_candidates=len(filtered),
        weights_used=weights,
    )


@router.post("/refresh")
async def refresh_jobs():
    """Pull fresh jobs from JSearch and ingest via Pub/Sub pipeline."""
    try:
        from pipeline.ingest import fetch_jsearch
        from pipeline.pubsub import publish_jobs, start_consumer, make_ingestion_handler

        queries = ["machine learning engineer", "data scientist", "software engineer remote"]
        new_df = fetch_jsearch(queries)

        if new_df.empty:
            return {"status": "ok", "new_jobs": 0, "message": "No new jobs from API"}

        jobs_list = new_df.to_dict(orient="records")
        publish_jobs(jobs_list)

        # Process the queue synchronously for Cloud Run (no background threads)
        handler = make_ingestion_handler()
        processed = 0
        from pipeline.pubsub import _local_queue
        import queue
        import json
        while True:
            try:
                raw = _local_queue.get_nowait()
                handler(json.loads(raw))
                processed += 1
            except queue.Empty:
                break

        return {"status": "ok", "new_jobs": processed, "fetched": len(jobs_list)}
    except Exception as e:
        logger.error(f"Refresh failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/download-jobs")
async def download_jobs(job_ids: str = ""):
    """Return top matched jobs as downloadable CSV."""
    # In practice called with jobs already ranked; here we return from snapshot
    from pipeline.ingest import SNAPSHOT_PATH
    import pandas as pd

    if not SNAPSHOT_PATH.exists():
        raise HTTPException(status_code=404, detail="No job snapshot found")

    df = pd.read_parquet(SNAPSHOT_PATH)
    if job_ids:
        ids = job_ids.split(",")
        df = df[df["job_id"].isin(ids)]

    df = df[["title", "company", "location", "salary_min", "salary_max", "description", "url"]].head(50)

    output = io.StringIO()
    df.to_csv(output, index=False)
    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=jobpilot_matches.csv"},
    )
