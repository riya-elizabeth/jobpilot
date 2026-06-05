"""
Job ingestion handler: Bloom Filter dedup → BGE embed → ChromaDB upsert.
This is the single code path used by all producers (scheduled fetcher, on-demand
/refresh). Moved from pipeline/pubsub.py; logic unchanged.
"""
import logging
from dataclasses import dataclass, field
from threading import Lock

logger = logging.getLogger(__name__)


@dataclass
class IngestionStats:
    ingested: int = 0
    skipped: int = 0
    _lock: Lock = field(default_factory=Lock, repr=False, compare=False)

    def add_ingested(self):
        with self._lock:
            self.ingested += 1

    def add_skipped(self):
        with self._lock:
            self.skipped += 1


def make_ingestion_handler(stats: IngestionStats):
    """
    Returns (handler, flush_bloom).

    handler(job: dict) → bool   True if job was new and ingested, False if duplicate.
    flush_bloom()               Persists the Bloom Filter to disk — call after a batch.
    """
    from pipeline.dedup import JobBloomFilter, make_key
    from pipeline.embed import get_chroma_collection, build_embed_text
    from sentence_transformers import SentenceTransformer
    import pandas as pd

    bloom = JobBloomFilter.load_or_create()
    collection = get_chroma_collection()
    model = SentenceTransformer("BAAI/bge-small-en-v1.5")

    def handle(job: dict) -> bool:
        key = make_key(
            job.get("title", ""),
            job.get("company", ""),
            job.get("location", ""),
        )
        if key in bloom:
            stats.add_skipped()
            logger.info(f"[dedup] Duplicate skipped: {job.get('title')} @ {job.get('company')}")
            return False

        bloom.add(key)
        row = pd.Series(job)
        text = build_embed_text(row)
        embedding = model.encode([text], normalize_embeddings=True)[0].tolist()

        collection.upsert(
            ids=[key],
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
                "posted_date": str(job.get("posted_date", "") or ""),
            }],
            documents=[text],
        )

        from db.jobs import insert_job
        insert_job({**job, "job_id": key})

        stats.add_ingested()
        logger.info(f"Ingested: {job.get('title')} @ {job.get('company')}")
        return True

    def flush_bloom():
        bloom.save()

    return handle, flush_bloom
