"""FastAPI application entry point."""
import logging
from contextlib import asynccontextmanager
from dotenv import load_dotenv
load_dotenv()  # Load .env before any module-level API clients are initialized

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import jobs, feedback
from api.routes.resume import router as resume_router, parse_router
from api.routes.analytics import router as analytics_router
from api.routes.health import router as health_router
from analytics.market import compute_analytics, load_snapshot
from learning.feedback_store import init_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup tasks: init DB, pre-compute analytics."""
    logger.info("Starting JobPilot API...")
    app.state.analytics_cache = {}
    init_db()
    df = load_snapshot()
    if not df.empty:
        app.state.analytics_cache.update(compute_analytics(df))
        logger.info(f"Analytics cached: {app.state.analytics_cache.get('total_jobs', 0):,} jobs")
    yield
    logger.info("Shutting down.")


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
app.include_router(health_router)          # /health (no prefix)
