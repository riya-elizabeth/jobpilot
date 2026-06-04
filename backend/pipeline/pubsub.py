"""
Google Cloud Pub/Sub streaming pipeline for live job ingestion.
Pattern adapted from BAX-423 Lab 3 (Kafka producer/consumer).

Topic: jobs-raw
Flow: JSearch API → producer → Pub/Sub → consumer → Bloom Filter → embed → ChromaDB

Local dev (USE_LIVE_API=False): uses an in-process queue to simulate Pub/Sub.
Production: uses real GCP Pub/Sub.
"""
import json
import logging
import os
import queue
import threading
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

USE_LIVE_API = os.getenv("USE_LIVE_API", "False").lower() == "true"
GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID", "")
TOPIC_ID = "jobs-raw"
SUBSCRIPTION_ID = "jobs-raw-sub"

# In-process queue for local dev (simulates Pub/Sub)
_local_queue: queue.Queue = queue.Queue()


# ── Producer ──────────────────────────────────────────────────────────────

def publish_jobs(jobs: list[dict]):
    """Push raw job dicts to Pub/Sub topic (or local queue in dev)."""
    if USE_LIVE_API and GCP_PROJECT_ID:
        _publish_gcp(jobs)
    else:
        _publish_local(jobs)


def _publish_local(jobs: list[dict]):
    for job in jobs:
        _local_queue.put(json.dumps(job).encode())
    logger.info(f"[LocalQueue] Published {len(jobs)} jobs")


def _publish_gcp(jobs: list[dict]):
    try:
        from google.cloud import pubsub_v1
        publisher = pubsub_v1.PublisherClient()
        topic_path = publisher.topic_path(GCP_PROJECT_ID, TOPIC_ID)
        futures = []
        for job in jobs:
            data = json.dumps(job).encode()
            futures.append(publisher.publish(topic_path, data))
        for f in futures:
            f.result()
        logger.info(f"[GCP Pub/Sub] Published {len(jobs)} jobs to {topic_path}")
    except Exception as e:
        logger.error(f"GCP publish failed: {e}. Falling back to local queue.")
        _publish_local(jobs)


# ── Consumer ──────────────────────────────────────────────────────────────

def start_consumer(on_message, blocking: bool = False):
    """
    Start consuming jobs from Pub/Sub.

    Args:
        on_message: callable(job_dict) — called for each new job
        blocking: if True, block until manually stopped (for scripts)
    """
    if USE_LIVE_API and GCP_PROJECT_ID:
        _consume_gcp(on_message, blocking)
    else:
        _consume_local(on_message, blocking)


def _consume_local(on_message, blocking: bool):
    def _loop():
        logger.info("[LocalQueue] Consumer started")
        while True:
            try:
                raw = _local_queue.get(timeout=1)
                job = json.loads(raw)
                on_message(job)
            except queue.Empty:
                if not blocking:
                    break

    if blocking:
        _loop()
    else:
        t = threading.Thread(target=_loop, daemon=True)
        t.start()
        return t


def _consume_gcp(on_message, blocking: bool):
    try:
        from google.cloud import pubsub_v1

        subscriber = pubsub_v1.SubscriberClient()
        subscription_path = subscriber.subscription_path(GCP_PROJECT_ID, SUBSCRIPTION_ID)

        def callback(message):
            try:
                job = json.loads(message.data.decode())
                on_message(job)
                message.ack()
            except Exception as e:
                logger.error(f"Consumer callback error: {e}")
                message.nack()

        future = subscriber.subscribe(subscription_path, callback=callback)
        logger.info(f"[GCP Pub/Sub] Consumer listening on {subscription_path}")

        if blocking:
            try:
                future.result()
            except KeyboardInterrupt:
                future.cancel()
    except Exception as e:
        logger.error(f"GCP subscribe failed: {e}. Falling back to local queue.")
        _consume_local(on_message, blocking)


# ── Ingestion handler (called by consumer) ────────────────────────────────

def make_ingestion_handler():
    """
    Returns a handler that deduplicates and embeds incoming jobs.
    Lazy-loads dependencies to avoid circular imports.
    """
    from pipeline.dedup import JobBloomFilter, make_key
    from pipeline.embed import get_chroma_collection, build_embed_text
    from sentence_transformers import SentenceTransformer
    import pandas as pd

    bloom = JobBloomFilter.load_or_create()
    collection = get_chroma_collection()
    model = SentenceTransformer("BAAI/bge-small-en-v1.5")

    def handle(job: dict) -> bool:
        """Returns True if the job was new and ingested, False if duplicate."""
        key = make_key(
            job.get("title", ""),
            job.get("company", ""),
            job.get("location", ""),
        )
        if key in bloom:
            return False  # Duplicate — skip

        bloom.add(key)
        row = pd.Series(job)
        text = build_embed_text(row)
        embedding = model.encode([text], normalize_embeddings=True)[0].tolist()

        job_id = key
        collection.upsert(
            ids=[job_id],
            embeddings=[embedding],
            metadatas=[{
                "title": str(job.get("title", "")),
                "company": str(job.get("company", "")),
                "location": str(job.get("location", "")),
                "salary_min": float(job.get("salary_min", 0) or 0),
                "salary_max": float(job.get("salary_max", 0) or 0),
                "skills": str(job.get("skills", "")),
                "job_type": str(job.get("job_type", "full-time")).lower(),
                "experience_years": int(job.get("experience_years", 0) or 0),
                "company_size": int(job.get("company_size", 0) or 0),
                "sponsors_visa": bool(job.get("sponsors_visa", False)),
                "industry": str(job.get("industry", "")),
                "remote": bool(job.get("remote", False)),
                "url": str(job.get("url", "")),
                # CHANGE: posted_date for time-based filtering
                "posted_date": str(job.get("posted_date", "") or ""),
            }],
            documents=[text],
        )
        logger.info(f"Ingested: {job.get('title')} @ {job.get('company')}")
        return True

    def flush():
        """Persist bloom filter state to disk after a batch."""
        bloom.save()

    return handle, flush
