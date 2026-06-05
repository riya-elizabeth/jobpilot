"""Smoke tests for the in-process streaming pipeline (queue_bus + IngestionStats)."""
import time
from pipeline import queue_bus
from pipeline.ingestion import IngestionStats


def test_publish_subscribe_calls_handler():
    """publish() → handler is called once per message."""
    calls = []

    def fake_handler(msg):
        calls.append(msg)

    # Reset module state between test runs
    queue_bus._stop_event.clear()
    queue_bus._consumer_thread = None

    queue_bus.subscribe(fake_handler)
    queue_bus.publish([{"title": f"Job {i}"} for i in range(5)])

    # Give the consumer thread up to 2s to drain all 5 messages
    deadline = time.monotonic() + 2.0
    while len(calls) < 5 and time.monotonic() < deadline:
        time.sleep(0.05)

    queue_bus.shutdown(timeout=1.0)

    assert len(calls) == 5
    assert all(isinstance(m, dict) for m in calls)


def test_ingestion_stats_threadsafe():
    """IngestionStats increments are safe to call from multiple threads."""
    import threading
    stats = IngestionStats()
    threads = [threading.Thread(target=stats.add_ingested) for _ in range(100)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert stats.ingested == 100


def test_publish_empty_list_noop():
    """Publishing an empty list doesn't crash and adds nothing to the queue."""
    queue_bus._stop_event.clear()
    queue_bus._consumer_thread = None
    calls = []
    queue_bus.subscribe(lambda m: calls.append(m))
    queue_bus.publish([])
    time.sleep(0.1)
    queue_bus.shutdown(timeout=1.0)
    assert calls == []
