"""FastAPI application entry point."""
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()  # Load .env before any module-level API clients are initialized

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import jobs, feedback
from api.routes.resume import router as resume_router, parse_router
from api.routes.analytics import router as analytics_router
from api.routes.health import router as health_router
from api.routes.scheduler import router as scheduler_router
from analytics.market import compute_analytics, load_snapshot
from db.jobs import init_db as init_jobs_db, is_empty, seed_from_parquet
from learning.feedback_store import init_db
from pipeline.ingestion import make_ingestion_handler, IngestionStats
from pipeline import queue_bus

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: init DB, start consumer thread, start scheduler, pre-compute analytics."""
    logger.info("Starting JobPilot API...")

    # Shared ingestion state — counters used by /refresh to report real batch results
    app.state.ingest_stats = IngestionStats()
    app.state.analytics_cache = {}

    init_db()

    # Seed SQLite jobs DB from parquet on first run
    init_jobs_db()
    SNAPSHOT_PATH = Path(__file__).parent / "data" / "jobs_snapshot.parquet"
    if is_empty():
        logger.info("Jobs DB empty — seeding from parquet snapshot...")
        seeded = seed_from_parquet(SNAPSHOT_PATH)
        logger.info(f"Seeded {seeded:,} jobs into SQLite")

    # Rebuild Bloom filter from SQLite if missing or significantly out of sync
    from pipeline.dedup import JobBloomFilter, BLOOM_PATH, make_key
    from db.jobs import as_dataframe as jobs_as_dataframe
    jobs_df = jobs_as_dataframe()
    db_count = len(jobs_df)
    existing_bf = JobBloomFilter.load() if BLOOM_PATH.exists() else None
    if existing_bf is None or existing_bf.count < db_count * 0.9:
        logger.info(f"Rebuilding Bloom filter (DB={db_count:,}, filter={existing_bf.count if existing_bf else 0:,})...")
        bf = JobBloomFilter(capacity=max(db_count * 2, 100_000))
        for row in jobs_df[["title", "company", "location"]].itertuples(index=False):
            bf.add(make_key(row.title, row.company, row.location))
        bf.save()
        logger.info(f"Bloom filter rebuilt: {bf.count:,} items")
    else:
        logger.info(f"Bloom filter up to date: {existing_bf.count:,} items")

    # Build handler and start the consumer daemon thread
    handler, flush_bloom = make_ingestion_handler(app.state.ingest_stats)
    app.state.flush_bloom = flush_bloom
    queue_bus.subscribe(handler)
    logger.info("Streaming consumer started")

    # Start scheduled background fetcher (can be disabled via env)
    if os.getenv("SCHEDULER_ENABLED", "true").lower() == "true":
        from pipeline.scheduler import start_scheduler
        start_scheduler()
        logger.info("Scheduled fetcher started")
    else:
        logger.info("Scheduler disabled (SCHEDULER_ENABLED=false)")

    # Pre-compute analytics from snapshot
    df = load_snapshot()
    if not df.empty:
        app.state.analytics_cache.update(compute_analytics(df))
        logger.info(f"Analytics cached: {app.state.analytics_cache.get('total_jobs', 0):,} jobs")

    yield

    # Shutdown: stop consumer and scheduler, persist bloom filter
    logger.info("Shutting down...")
    from pipeline.scheduler import stop_scheduler
    stop_scheduler()
    queue_bus.shutdown()
    flush_bloom()
    logger.info("Shutdown complete.")


app = FastAPI(title="JobPilot API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(jobs.router, prefix="/api")
app.include_router(feedback.router, prefix="/api")
app.include_router(resume_router, prefix="/api")
app.include_router(parse_router)           # /parse-resume (no prefix — matches frontend)
app.include_router(analytics_router, prefix="/api")
app.include_router(scheduler_router, prefix="/api")
app.include_router(health_router)          # /health (no prefix)
