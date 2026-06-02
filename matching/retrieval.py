"""
Job retrieval — BGE embedding-based ANN search via ChromaDB.
Also implements BM25 baseline for benchmarking (BAX-423 Lecture 5).
"""
import logging
from pathlib import Path
from typing import Optional

from rank_bm25 import BM25Okapi

logger = logging.getLogger(__name__)

CHROMA_DIR = Path(__file__).parent.parent / "chroma_db"
COLLECTION_NAME = "jobs"
TOP_K = 200  # over-retrieve before filtering


def get_collection():
    import chromadb
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def retrieve_bge(
    query_embedding: list[float],
    n_results: int = TOP_K,
    where: Optional[dict] = None,
) -> list[dict]:
    """
    ANN retrieval using BGE embeddings + ChromaDB.
    Returns list of job dicts with metadata + similarity score.
    """
    collection = get_collection()
    kwargs = dict(
        query_embeddings=[query_embedding],
        n_results=min(n_results, collection.count() or 1),
        include=["metadatas", "distances", "documents"],
    )
    if where:
        kwargs["where"] = where

    results = collection.query(**kwargs)

    jobs = []
    for i, meta in enumerate(results["metadatas"][0]):
        job = dict(meta)
        # ChromaDB cosine distance → similarity (1 - distance)
        job["embedding_sim"] = 1.0 - results["distances"][0][i]
        job["job_id"] = results["ids"][0][i]
        job["embed_text"] = results["documents"][0][i]
        jobs.append(job)
    return jobs


def retrieve_bm25(query_text: str, job_docs: list[dict], n_results: int = TOP_K) -> list[dict]:
    """
    BM25 keyword retrieval for benchmarking against BGE.
    job_docs: list of dicts with 'embed_text' and metadata fields.
    """
    corpus = [doc.get("embed_text", "").split() for doc in job_docs]
    bm25 = BM25Okapi(corpus)
    scores = bm25.get_scores(query_text.split())

    ranked = sorted(
        zip(scores, job_docs), key=lambda x: x[0], reverse=True
    )[:n_results]

    result = []
    for score, job in ranked:
        j = dict(job)
        j["bm25_score"] = float(score)
        result.append(j)
    return result
