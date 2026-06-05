"""
Scheduled job fetcher — background producer for the streaming pipeline.

Wakes every `interval_sec` seconds, fetches from JSearch using the same
persona-archetype queries as the on-demand /refresh endpoint, and publishes
results to the in-process queue bus. The consumer thread handles dedup + embed.

Controlled at runtime via POST /api/scheduler/start and /api/scheduler/stop.
Set SCHEDULER_ENABLED=false to skip auto-start at application startup.
"""
import logging
import os
import threading
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

_stop_event: threading.Event = threading.Event()
_SCHEDULER_THREAD: threading.Thread | None = None
_current_interval: int = int(os.getenv("FETCH_INTERVAL_SEC", "21600"))  # default 6h
_last_tick_at: datetime | None = None
_DEFAULT_INTERVAL: int = int(os.getenv("FETCH_INTERVAL_SEC", "21600"))


def is_running() -> bool:
    return _SCHEDULER_THREAD is not None and _SCHEDULER_THREAD.is_alive()


def start_scheduler(interval_sec: int | None = None) -> threading.Thread:
    """
    Start the scheduler daemon thread.
    If already running, stop it first then restart with the new interval.
    interval_sec defaults to FETCH_INTERVAL_SEC env var (default 6h).
    """
    global _SCHEDULER_THREAD, _current_interval

    if is_running():
        stop_scheduler()

    _stop_event.clear()
    _current_interval = interval_sec if interval_sec is not None else _DEFAULT_INTERVAL

    def _loop():
        logger.info(f"[Scheduler] Started — tick interval {_current_interval}s")
        while not _stop_event.is_set():
            _tick()
            _stop_event.wait(timeout=_current_interval)
        logger.info("[Scheduler] Stopped")

    _SCHEDULER_THREAD = threading.Thread(target=_loop, daemon=True, name="jobpilot-scheduler")
    _SCHEDULER_THREAD.start()
    return _SCHEDULER_THREAD


def stop_scheduler(timeout: float = 2.0) -> None:
    """Signal the scheduler to stop and wait for the thread to exit."""
    _stop_event.set()
    if _SCHEDULER_THREAD is not None:
        _SCHEDULER_THREAD.join(timeout=timeout)


def get_status() -> dict:
    return {
        "running": is_running(),
        "interval_sec": _current_interval,
        "last_tick_at": _last_tick_at.isoformat() if _last_tick_at else None,
    }


def _tick() -> None:
    """One fetch-and-publish cycle."""
    global _last_tick_at
    try:
        from pipeline.ingest import fetch_jsearch
        from pipeline import queue_bus
        from api.routes.jobs import REFRESH_QUERIES

        logger.info("[Scheduler] Tick — fetching jobs")
        df = fetch_jsearch(REFRESH_QUERIES, pages=1)
        _last_tick_at = datetime.now(timezone.utc)

        if df.empty:
            logger.info("[Scheduler] No jobs returned this tick")
            return

        queue_bus.publish(df.to_dict(orient="records"))
        logger.info(f"[Scheduler] Published {len(df)} jobs to queue")
    except Exception as e:
        logger.error(f"[Scheduler] Tick failed: {e}", exc_info=True)
