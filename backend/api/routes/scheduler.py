"""Scheduler control endpoints — start, stop, and inspect the background fetcher."""
from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter()


class StartRequest(BaseModel):
    interval_sec: int = Field(
        default=21600,
        ge=10,
        description="How often to fetch new jobs (seconds). Minimum 10s.",
    )


@router.post("/scheduler/start")
def start_scheduler(body: StartRequest):
    """
    Start (or restart) the background job fetcher with the given interval.
    If already running, it is stopped first and restarted with the new interval.
    """
    from pipeline.scheduler import start_scheduler as _start, get_status
    _start(interval_sec=body.interval_sec)
    return {"message": f"Scheduler started with interval {body.interval_sec}s", **get_status()}


@router.post("/scheduler/stop")
def stop_scheduler():
    """Stop the background job fetcher. On-demand /refresh still works."""
    from pipeline.scheduler import stop_scheduler as _stop, get_status
    _stop()
    return {"message": "Scheduler stopped", **get_status()}


@router.get("/scheduler/status")
def scheduler_status():
    """Return whether the scheduler is running, its interval, and when it last ticked."""
    from pipeline.scheduler import get_status
    return get_status()
