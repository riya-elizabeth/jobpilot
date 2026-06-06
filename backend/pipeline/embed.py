"""
BGE embedding pipeline + ChromaDB ingestion.
Technique from BAX-423 Lecture 5 — Embeddings & Vector Semantics.

Run offline to pre-build the ChromaDB index.
Do NOT call this at app startup — too slow.

Usage:
    python pipeline/embed.py [--parquet data/jobs_snapshot.parquet]
"""
import argparse
import logging
import os
from pathlib import Path

import chromadb
import pandas as pd
from sentence_transformers import SentenceTransformer

from pipeline.dedup import build_bloom_from_snapshot

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent.parent / "data"
CHROMA_DIR = Path(__file__).parent.parent / "chroma_db"
SNAPSHOT_PATH = DATA_DIR / "jobs_snapshot.parquet"
COLLECTION_NAME = "jobs"
BATCH_SIZE = 256

MODEL_NAME = "BAAI/bge-small-en-v1.5"


def build_embed_text(row: pd.Series) -> str:
    """Construct the text to embed for a job posting.
    No manual truncation — sentence_transformers truncates at the model's
    512-token limit, so passing the full description maximises signal."""
    skills_str = row.get("skills", "") or ""
    description = str(row.get("description", "") or "")
    title = str(row.get("title", "") or "")
    return f"{title}. Skills: {skills_str}. {description}"


def get_chroma_collection(reset: bool = False) -> chromadb.Collection:
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    if reset:
        try:
            client.delete_collection(COLLECTION_NAME)
        except Exception:
            pass
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )
    return collection


def build_index(parquet_path: str = str(SNAPSHOT_PATH), reset: bool = False):
    """Embed all jobs and upsert to ChromaDB. Build Bloom Filter from snapshot."""
    df = pd.read_parquet(parquet_path)
    logger.info(f"Loaded {len(df):,} jobs from {parquet_path}")

    # Build Bloom Filter from existing snapshot
    logger.info("Building Bloom Filter from snapshot...")
    build_bloom_from_snapshot(df)

    logger.info(f"Loading embedding model: {MODEL_NAME}")
    model = SentenceTransformer(MODEL_NAME)

    collection = get_chroma_collection(reset=reset)
    existing_count = collection.count()
    logger.info(f"ChromaDB collection has {existing_count:,} existing docs")

    # Get already-indexed IDs to avoid re-embedding
    existing_ids = set()
    if existing_count > 0 and not reset:
        # Fetch in batches to avoid memory issues
        offset = 0
        batch = 100
        while True:
            res = collection.get(limit=batch, offset=offset, include=[])
            if not res["ids"]:
                break
            existing_ids.update(res["ids"])
            offset += batch

    new_df = df[~df["job_id"].isin(existing_ids)]
    logger.info(f"Jobs to embed: {len(new_df):,} (skipping {len(existing_ids):,} already indexed)")

    if new_df.empty:
        logger.info("Nothing new to embed.")
        return

    # Deduplicate within new_df (same job_id from different sources)
    new_df = new_df.drop_duplicates(subset="job_id")
    texts = [build_embed_text(row) for _, row in new_df.iterrows()]
    job_ids = new_df["job_id"].tolist()
    metadatas = []
    for _, row in new_df.iterrows():
        metadatas.append({
            "title": str(row.get("title", "") or ""),
            "company": str(row.get("company", "") or ""),
            "location": str(row.get("location", "") or ""),
            "salary_min": float(row.get("salary_min", 0) or 0),
            "salary_max": float(row.get("salary_max", 0) or 0),
            "skills": str(row.get("skills", "") or ""),
            "job_type": str(row.get("job_type", "full-time") or "full-time").lower(),
            "experience_years": int(row.get("experience_years", 0) or 0),
            "company_size": int(row.get("company_size", 0) or 0),
            "sponsors_visa": bool(row.get("sponsors_visa", False)),
            "industry": str(row.get("industry", "") or ""),
            "remote": bool(row.get("remote", False)),
            "url": str(row.get("url", "") or ""),
            # CHANGE: posted_date stored as string in ChromaDB metadata
            "posted_date": str(row.get("posted_date", "") or ""),
        })

    # Embed and upsert in batches
    total = len(texts)
    for i in range(0, total, BATCH_SIZE):
        batch_texts = texts[i : i + BATCH_SIZE]
        batch_ids = job_ids[i : i + BATCH_SIZE]
        batch_meta = metadatas[i : i + BATCH_SIZE]

        embeddings = model.encode(
            batch_texts, normalize_embeddings=True, show_progress_bar=False
        ).tolist()

        collection.upsert(
            ids=batch_ids,
            embeddings=embeddings,
            metadatas=batch_meta,
            documents=batch_texts,
        )
        logger.info(f"Upserted {min(i + BATCH_SIZE, total):,}/{total:,} jobs")

    logger.info(f"ChromaDB index built: {collection.count():,} total docs in '{COLLECTION_NAME}'")


def embed_query(text: str, model: SentenceTransformer) -> list[float]:
    """Embed a single query string (user profile summary)."""
    return model.encode([text], normalize_embeddings=True)[0].tolist()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--parquet", default=str(SNAPSHOT_PATH))
    parser.add_argument("--reset", action="store_true", help="Clear and rebuild index")
    args = parser.parse_args()
    build_index(args.parquet, reset=args.reset)
