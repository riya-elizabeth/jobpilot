"""
In-process streaming bus for job ingestion.

A single queue.Queue connects N producers (the /refresh endpoint, the scheduled
fetcher) to one consumer thread that runs for the lifetime of the application.
Replaces the previous GCP Pub/Sub abstraction — single-container deployment
makes a distributed broker unnecessary.
"""
import logging
import queue
import threading
from typing import Callable

logger = logging.getLogger(__name__)

_queue: queue.Queue = queue.Queue()
_consumer_thread: threading.Thread | None = None
_stop_event: threading.Event = threading.Event()


def publish(messages: list[dict]) -> None:
    """Push messages onto the queue. Producers call this."""
    for msg in messages:
        _queue.put(msg)
    logger.info(f"[queue_bus] Published {len(messages)} messages")


def subscribe(handler: Callable[[dict], None]) -> threading.Thread:
    """Start the consumer daemon thread. Must be called exactly once at startup."""
    global _consumer_thread
    if _consumer_thread is not None and _consumer_thread.is_alive():
        logger.warning("[queue_bus] subscribe() called but consumer already running")
        return _consumer_thread

    def _loop():
        logger.info("[queue_bus] Consumer thread started")
        while not _stop_event.is_set():
            try:
                msg = _queue.get(timeout=1)
            except queue.Empty:
                continue
            logger.info(f"[queue_bus] Consuming: {msg.get('title','?')} @ {msg.get('company','?')}")
            try:
                handler(msg)
            except Exception as e:
                logger.error(f"[queue_bus] Handler raised: {e}", exc_info=True)
        logger.info("[queue_bus] Consumer thread stopping")

    _consumer_thread = threading.Thread(target=_loop, daemon=True, name="jobpilot-consumer")
    _consumer_thread.start()
    return _consumer_thread


def shutdown(timeout: float = 2.0) -> None:
    """Signal the consumer to stop and wait for it to exit."""
    _stop_event.set()
    if _consumer_thread is not None:
        _consumer_thread.join(timeout=timeout)
