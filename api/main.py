"""FastAPI application entry point."""
import logging
import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv
load_dotenv()  # Load .env before any module-level API clients are initialized

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import jobs, feedback, resume
from fastapi import UploadFile, File
from analytics.market import compute_analytics, load_snapshot
from api.models import AnalyticsResponse
from learning.feedback_store import init_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Cache analytics at startup
_analytics_cache: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup tasks: init DB, pre-compute analytics."""
    logger.info("Starting JobPilot API...")
    init_db()
    df = load_snapshot()
    if not df.empty:
        _analytics_cache.update(compute_analytics(df))
        logger.info(f"Analytics cached: {_analytics_cache.get('total_jobs', 0):,} jobs")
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
app.include_router(resume.router, prefix="/api")


@app.get("/api/analytics", response_model=AnalyticsResponse)
async def get_analytics():
    if not _analytics_cache:
        df = load_snapshot()
        _analytics_cache.update(compute_analytics(df))
    return AnalyticsResponse(**_analytics_cache)


@app.post("/parse-resume")
async def parse_resume_endpoint(file: UploadFile = File(...)):
    from resume.parser import parse_resume
    pdf_bytes = await file.read()
    profile = parse_resume(pdf_bytes)
    return profile


@app.get("/health")
async def health():
    return {"status": "ok"}
