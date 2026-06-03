"""
Bloom Filter-based deduplication for job postings.
Technique from BAX-423 Lecture 2 — probabilistic data structures.

Design:
- Primary check: Bloom Filter (O(1), in-memory, ~1% false positive rate)
- Secondary check: ChromaDB document ID (safety net for false positives)
- Key: SHA256(title + company + location)[:16]

False positives mean we occasionally skip a non-duplicate — acceptable.
False negatives are impossible — no duplicate ever slips through.
"""
import hashlib
import logging
import math
import pickle
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

BLOOM_PATH = Path(__file__).parent.parent / "data" / "bloom_filter.pkl"


class JobBloomFilter:
    """
    Bit-array Bloom Filter for job deduplication.
    Implements the same algorithm taught in BAX-423 Lecture 2.

    Parameters:
        capacity: expected number of unique items
        error_rate: acceptable false positive probability (default 1%)
    """

    def __init__(self, capacity: int = 100_000, error_rate: float = 0.01):
        self.capacity = capacity
        self.error_rate = error_rate
        # Optimal bit array size: m = -n * ln(p) / (ln(2))^2
        self.size = math.ceil(
            -capacity * math.log(error_rate) / (math.log(2) ** 2)
        )
        # Optimal number of hash functions: k = (m/n) * ln(2)
        self.num_hashes = max(1, round((self.size / capacity) * math.log(2)))
        self.bit_array = bytearray(math.ceil(self.size / 8))
        self.count = 0
        logger.info(
            f"BloomFilter: size={self.size:,} bits, "
            f"k={self.num_hashes} hashes, capacity={capacity:,}"
        )

    def _hash_positions(self, key: str) -> list[int]:
        """Generate k hash positions for a key using double hashing."""
        h1 = int(hashlib.md5(key.encode()).hexdigest(), 16)
        h2 = int(hashlib.sha1(key.encode()).hexdigest(), 16)
        return [(h1 + i * h2) % self.size for i in range(self.num_hashes)]

    def _set_bit(self, pos: int):
        self.bit_array[pos // 8] |= 1 << (pos % 8)

    def _get_bit(self, pos: int) -> bool:
        return bool(self.bit_array[pos // 8] & (1 << (pos % 8)))

    def add(self, key: str):
        for pos in self._hash_positions(key):
            self._set_bit(pos)
        self.count += 1

    def __contains__(self, key: str) -> bool:
        """Return True if key was probably added before (may have false positives)."""
        return all(self._get_bit(pos) for pos in self._hash_positions(key))

    def save(self, path: Path = BLOOM_PATH):
        path.parent.mkdir(exist_ok=True)
        with open(path, "wb") as f:
            pickle.dump(self, f)
        logger.info(f"Bloom filter saved ({self.count:,} items)")

    @classmethod
    def load(cls, path: Path = BLOOM_PATH) -> Optional["JobBloomFilter"]:
        if not path.exists():
            return None
        with open(path, "rb") as f:
            bf = pickle.load(f)
        logger.info(f"Bloom filter loaded ({bf.count:,} items)")
        return bf

    @classmethod
    def load_or_create(cls, capacity: int = 100_000) -> "JobBloomFilter":
        existing = cls.load()
        if existing is not None:
            return existing
        return cls(capacity=capacity)


def make_key(title: str, company: str, location: str) -> str:
    title = str(title or "").lower().strip()
    company = str(company or "").lower().strip()
    location = str(location or "").lower().strip()
    raw = f"{title}|{company}|{location}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def filter_new_jobs(jobs: list[dict], bloom: JobBloomFilter) -> tuple[list[dict], int]:
    """
    Filter out jobs already seen by the Bloom Filter.

    Returns:
        (new_jobs, skipped_count)
    """
    new_jobs = []
    skipped = 0
    for job in jobs:
        key = make_key(
            job.get("title", ""),
            job.get("company", ""),
            job.get("location", ""),
        )
        if key in bloom:
            skipped += 1
        else:
            bloom.add(key)
            new_jobs.append(job)
    return new_jobs, skipped


def build_bloom_from_snapshot(df) -> JobBloomFilter:
    """Initialize Bloom Filter from existing Parquet snapshot."""
    bf = JobBloomFilter(capacity=max(len(df) * 2, 100_000))
    for _, row in df.iterrows():
        key = make_key(row["title"], row["company"], row["location"])
        bf.add(key)
    bf.save()
    return bf
