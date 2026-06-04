"""Job search and refresh endpoints."""
import logging
import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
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

# Lazy-loaded description lookup (job_id → full description text)
_desc_cache: dict | None = None


def _get_desc_map() -> dict:
    global _desc_cache
    if _desc_cache is None:
        try:
            from pipeline.ingest import SNAPSHOT_PATH
            import pandas as pd
            df = pd.read_parquet(str(SNAPSHOT_PATH), columns=["job_id", "description"])
            _desc_cache = dict(zip(df["job_id"], df["description"].fillna("")))
            logger.info(f"Description cache loaded: {len(_desc_cache):,} entries")
        except Exception as e:
            logger.warning(f"Could not load description cache: {e}")
            _desc_cache = {}
    return _desc_cache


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

    # Step 4: Enrich with full description — parquet for Kaggle jobs, embed_text fallback for JSearch jobs
    desc_map = _get_desc_map()
    for job in ranked:
        if not job.get("description"):
            jid = job.get("job_id", "")
            if jid in desc_map:
                job["description"] = desc_map[jid]
            else:
                # JSearch jobs aren't in the parquet; extract description from embed_text
                # embed_text format: "{title}. Skills: {skills}. {description[:300]}"
                embed_text = job.get("embed_text", "")
                skills_marker = ". Skills: "
                idx = embed_text.find(skills_marker)
                if idx != -1:
                    rest = embed_text[idx + len(skills_marker):]
                    # skip past the skills list to the description (find ". " after skills)
                    dot_idx = rest.find(". ")
                    job["description"] = rest[dot_idx + 2:] if dot_idx != -1 else rest
                else:
                    job["description"] = embed_text

    # Step 5: Build response with explanations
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
            description=str(job.get("description", "") or ""),
            # CHANGE: pass posted_date through to frontend
            posted_date=str(job.get("posted_date", "") or ""),
        ))

    return SearchResponse(
        jobs=results,
        total_candidates=len(filtered),
        weights_used=weights,
    )


@router.post("/refresh")
async def refresh_jobs(request: Request):
    """Pull fresh jobs from JSearch and ingest via Pub/Sub pipeline."""
    try:
        from pipeline.ingest import fetch_jsearch, FIXTURE_PATH
        from pipeline.pubsub import publish_jobs, make_ingestion_handler

        # One query per persona archetype — pages=1 to stay within 200 req/month free tier
        queries = [
            # Aisha — ML career pivoter (entry/mid ML roles)
            "machine learning engineer",
            "junior machine learning engineer",
            # Marcus — new grad (entry-level, no experience required)
            "entry level data scientist",
            "junior data analyst",
            # Priya — experienced / niche (senior, high-salary roles)
            "senior data scientist",
            "staff machine learning engineer",
            # Kenji — international / visa-constrained (full-time, big tech)
            "data scientist full time",
            "software engineer remote full time",
        ]
        new_df = fetch_jsearch(queries, pages=1)

        if new_df.empty:
            return {"status": "ok", "new_jobs": 0, "fetched": 0, "date_range": ""}

        jobs_list = new_df.to_dict(orient="records")
        publish_jobs(jobs_list)

        # Compute posting date range from fixture metadata (before normalization loses dates)
        date_range = ""
        try:
            import json as _json
            if FIXTURE_PATH.exists():
                with open(FIXTURE_PATH) as f:
                    raw_jobs = _json.load(f)
                dates = [
                    j.get("job_posted_at_datetime_utc", "")
                    for j in raw_jobs
                    if j.get("job_posted_at_datetime_utc")
                ]
                if dates:
                    dates_sorted = sorted(dates)
                    oldest = dates_sorted[0][:10]
                    newest = dates_sorted[-1][:10]
                    date_range = f"{oldest} to {newest}" if oldest != newest else oldest
        except Exception:
            pass

        # Process the queue synchronously — count only truly new (non-duplicate) jobs
        handler, flush_bloom = make_ingestion_handler()
        ingested = 0
        skipped = 0
        from pipeline.pubsub import _local_queue
        import queue
        import json
        while True:
            try:
                raw = _local_queue.get_nowait()
                if handler(json.loads(raw)):
                    ingested += 1
                else:
                    skipped += 1
            except queue.Empty:
                break
        if ingested > 0:
            flush_bloom()  # persist bloom filter so next refresh sees these as duplicates

            # Append truly new jobs to Parquet snapshot so analytics reflect them
            try:
                from pipeline.ingest import SNAPSHOT_PATH
                import pandas as pd
                # Only append jobs that passed dedup (ingested count > 0 means some were new)
                # Re-filter new_df against bloom isn't easy here; append full new_df and
                # deduplicate by job_id so the snapshot stays clean
                if SNAPSHOT_PATH.exists():
                    existing = pd.read_parquet(SNAPSHOT_PATH)
                    combined = pd.concat([existing, new_df], ignore_index=True)
                    combined = combined.drop_duplicates(subset="job_id")
                    combined.to_parquet(SNAPSHOT_PATH, index=False)
                    logger.info(f"Snapshot updated: {len(combined):,} total jobs")
                else:
                    new_df.to_parquet(SNAPSHOT_PATH, index=False)
            except Exception as e:
                logger.warning(f"Snapshot update failed (non-fatal): {e}")

            # Invalidate analytics cache so next visit to Market Analytics recomputes
            try:
                request.app.state.analytics_cache.clear()
                logger.info("Analytics cache cleared — will recompute on next request")
            except Exception as e:
                logger.warning(f"Cache invalidation failed (non-fatal): {e}")

        return {
            "status": "ok",
            "new_jobs": ingested,
            "fetched": len(jobs_list),
            "duplicates_skipped": skipped,
            "date_range": date_range,
        }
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
