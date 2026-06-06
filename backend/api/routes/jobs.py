"""Job search and refresh endpoints."""

import io
import json
import logging
import time

import pandas as pd
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from api.schemas.jobs import SearchRequest, SearchResponse, JobResult, RefreshRequest
from matching.retrieval import retrieve_bge
from matching.filters import apply_hard_filters
from matching.scorer import rank_jobs
from matching.explain import (
    generate_explanation,
    generate_explanation_bullets,
    generate_flag,
)
from learning.feedback_store import load_weights, derive_profile_id
from pipeline.embed import embed_query, get_chroma_collection

logger = logging.getLogger(__name__)
router = APIRouter()

# One query per persona archetype — pages=3 per query (~6 req per refresh with 2 queries).
# Exported so scheduler.py can import the same list without duplication.
REFRESH_QUERIES = [
    "machine learning engineer",
    "data scientist",
    "data analyst",
    "business analyst",
    "analytics engineer",
    "ml operations engineerbusiness intelligence analyst",
    "research scientist with visa sponsorship in USA",
    "AI engineer",
    # "junior machine learning engineer",
    # "entry level data scientist",
    # "junior data analyst",
    # "senior data scientist",
    # "staff machine learning engineer",
    # "data scientist full time",
    # "software engineer remote full time",
]


def build_user_queries(
    target_roles: list[str], locations: list[str] | None = None
) -> list[str]:
    """Build JSearch query strings from the user's target roles and locations.
    Falls back to REFRESH_QUERIES when no roles are provided.
    When locations are given, produces role+location combos capped at 4 queries."""
    roles = [r.strip() for r in target_roles if r and r.strip()]
    locs = [l.strip() for l in (locations or []) if l and l.strip()]
    if not roles:
        return REFRESH_QUERIES
    if not locs:
        return roles[:4]
    # Cross product of up to 2 roles × 2 locations = max 4 queries
    queries = [f"{role} in {loc}" for role in roles[:2] for loc in locs[:2]]
    return queries[:4]


# Lazy-loaded shared model (loaded once at first request)
_model = None

# Lazy-loaded description lookup (job_id → full description text)
_desc_cache: dict | None = None


def _get_desc_map() -> dict:
    global _desc_cache
    if _desc_cache is None:
        try:
            from pipeline.ingest import SNAPSHOT_PATH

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
    target = ", ".join(profile.get("target_roles", []))
    skills = ", ".join(profile.get("skills", []))
    locations = ", ".join(profile.get("locations", []))
    base = f"{target}. Skills: {skills}. Location: {locations}."
    if profile.get("needs_visa"):
        base += " Visa sponsorship available, H-1B sponsor, OPT/CPT friendly."
    return base


def _append_to_snapshot(new_df: pd.DataFrame) -> None:
    """Append new jobs to the Parquet snapshot, deduping by job_id."""
    from pipeline.ingest import SNAPSHOT_PATH

    try:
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


def _compute_date_range() -> str:
    """Read posting dates from the JSearch fixture for the refresh banner."""
    from pipeline.ingest import FIXTURE_PATH

    try:
        if FIXTURE_PATH.exists():
            with open(FIXTURE_PATH) as f:
                raw_jobs = json.load(f)
            dates = [
                j.get("job_posted_at_datetime_utc", "")
                for j in raw_jobs
                if j.get("job_posted_at_datetime_utc")
            ]
            if dates:
                dates_sorted = sorted(dates)
                oldest, newest = dates_sorted[0][:10], dates_sorted[-1][:10]
                return f"{oldest} to {newest}" if oldest != newest else oldest
    except Exception:
        pass
    return ""


@router.post("/search", response_model=SearchResponse)
async def search_jobs(request: SearchRequest):
    profile = request.profile.model_dump()

    query_text = build_query_text(profile)
    model = get_model()
    query_embedding = embed_query(query_text, model)

    weights = load_weights(derive_profile_id(profile))

    # Step 1: ANN retrieval — widen pool when visa sponsorship needed
    n_candidates = 400 if profile.get("needs_visa") else 200
    candidates = retrieve_bge(query_embedding, n_results=n_candidates)
    if not candidates:
        return SearchResponse(jobs=[], total_candidates=0, weights_used=weights)

    # Step 1b: Attach full description to each candidate before filtering.
    # embed_text only holds 300 chars — not enough for experience regex to work.
    # The Parquet desc_map has the full text and is lazy-loaded once.
    desc_map = _get_desc_map()
    for job in candidates:
        jid = job.get("job_id", "")
        if jid in desc_map:
            job["description"] = desc_map[jid]

    # Step 2: Hard filters
    filtered = apply_hard_filters(candidates, profile)

    # Step 3: Score + diversity + rank
    ranked = rank_jobs(filtered, profile, weights=weights, top_n=request.top_n)

    # Step 4: Enrich with full description (desc_map already loaded above; fill any gaps)
    for job in ranked:
        if not job.get("description"):
            jid = job.get("job_id", "")
            if jid in desc_map:
                job["description"] = desc_map[jid]
            else:
                embed_text = job.get("embed_text", "")
                skills_marker = ". Skills: "
                idx = embed_text.find(skills_marker)
                if idx != -1:
                    rest = embed_text[idx + len(skills_marker) :]
                    dot_idx = rest.find(". ")
                    job["description"] = rest[dot_idx + 2 :] if dot_idx != -1 else rest
                else:
                    job["description"] = embed_text

    # Step 5: Build response with explanations
    results = []
    for job in ranked:
        explanation = generate_explanation(job, profile)
        explanation_bullets = generate_explanation_bullets(job, profile)
        flag = generate_flag(job, profile)
        results.append(
            JobResult(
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
                explanation_bullets=explanation_bullets,
                flag=flag,
                description=str(job.get("description", "") or ""),
                posted_date=str(job.get("posted_date", "") or ""),
                experience_years=int(job.get("experience_years", 0) or 0),
            )
        )

    return SearchResponse(
        jobs=results,
        total_candidates=len(filtered),
        weights_used=weights,
    )


@router.post("/refresh")
async def refresh_jobs(request: Request, body: RefreshRequest | None = None):
    """Fetch fresh jobs from JSearch and push through the streaming pipeline."""
    try:
        from pipeline.ingest import fetch_jsearch
        from pipeline import queue_bus
        from pipeline.ingestion import IngestionStats

        queries = build_user_queries(
            body.target_roles if body else [],
            body.locations if body else [],
        )
        logger.info(f"[refresh] Using {len(queries)} queries: {queries}")
        new_df = fetch_jsearch(queries, pages=3)
        if new_df.empty:
            return {
                "status": "ok",
                "new_jobs": 0,
                "fetched": 0,
                "duplicates_skipped": 0,
                "date_range": "",
            }

        stats: IngestionStats = request.app.state.ingest_stats
        pre_ingested = stats.ingested
        pre_skipped = stats.skipped

        records = new_df.to_dict(orient="records")
        queue_bus.publish(records)

        # Short bounded wait (5s) so the frontend gets real counts for its banner
        # and the follow-up /search call sees newly-ingested jobs.
        deadline = time.monotonic() + 5.0
        target = pre_ingested + pre_skipped + len(records)
        while time.monotonic() < deadline:
            if stats.ingested + stats.skipped >= target:
                break
            time.sleep(0.05)

        new_jobs = stats.ingested - pre_ingested
        dupes = stats.skipped - pre_skipped
        still_processing = (new_jobs + dupes) < len(records)

        if new_jobs > 0:
            _append_to_snapshot(new_df)
            request.app.state.flush_bloom()
            try:
                request.app.state.analytics_cache.clear()
                logger.info("Analytics cache cleared after refresh")
            except Exception as e:
                logger.warning(f"Cache invalidation failed (non-fatal): {e}")

        return {
            "status": "ok",
            "new_jobs": new_jobs,
            "fetched": len(records),
            "duplicates_skipped": dupes,
            "still_processing": still_processing,
            "date_range": _compute_date_range(),
        }
    except Exception as e:
        logger.error(f"Refresh failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/download-jobs")
async def download_jobs(job_ids: str = ""):
    from pipeline.ingest import SNAPSHOT_PATH

    if not SNAPSHOT_PATH.exists():
        raise HTTPException(status_code=404, detail="No job snapshot found")

    df = pd.read_parquet(SNAPSHOT_PATH)
    if job_ids:
        ids = job_ids.split(",")
        df = df[df["job_id"].isin(ids)]

    df = df[
        [
            "title",
            "company",
            "location",
            "salary_min",
            "salary_max",
            "description",
            "url",
        ]
    ].head(50)

    output = io.StringIO()
    df.to_csv(output, index=False)
    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=jobpilot_matches.csv"},
    )
