"""
SQLite store for job postings — source of truth for analytics and dedup.

On first run, seed_from_parquet() loads the existing snapshot and primes
the Bloom Filter. Subsequent live-API ingestions write here alongside ChromaDB.
"""
import logging
import sqlite3
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent.parent / "data" / "jobs.db"

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS jobs (
    job_id        TEXT PRIMARY KEY,
    title         TEXT NOT NULL DEFAULT '',
    company       TEXT NOT NULL DEFAULT '',
    location      TEXT NOT NULL DEFAULT '',
    salary_min    REAL DEFAULT 0,
    salary_max    REAL DEFAULT 0,
    description   TEXT DEFAULT '',
    skills        TEXT DEFAULT '',
    job_type      TEXT DEFAULT 'full-time',
    experience_years INTEGER DEFAULT 0,
    company_size  INTEGER DEFAULT 0,
    sponsors_visa INTEGER DEFAULT 0,
    industry      TEXT DEFAULT '',
    remote        INTEGER DEFAULT 0,
    url           TEXT DEFAULT '',
    posted_date   TEXT DEFAULT ''
);
"""


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_connection() as conn:
        conn.executescript(_CREATE_TABLE)


def is_empty() -> bool:
    with get_connection() as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM jobs").fetchone()
        return row["cnt"] == 0


def insert_job(job: dict):
    sql = """
        INSERT OR IGNORE INTO jobs
            (job_id, title, company, location, salary_min, salary_max,
             description, skills, job_type, experience_years, company_size,
             sponsors_visa, industry, remote, url, posted_date)
        VALUES
            (:job_id, :title, :company, :location, :salary_min, :salary_max,
             :description, :skills, :job_type, :experience_years, :company_size,
             :sponsors_visa, :industry, :remote, :url, :posted_date)
    """
    row = {
        "job_id":           str(job.get("job_id", "")),
        "title":            str(job.get("title", "")),
        "company":          str(job.get("company", "")),
        "location":         str(job.get("location", "")),
        "salary_min":       float(job.get("salary_min", 0) or 0),
        "salary_max":       float(job.get("salary_max", 0) or 0),
        "description":      str(job.get("description", "")),
        "skills":           str(job.get("skills", "")),
        "job_type":         str(job.get("job_type", "full-time")).lower(),
        "experience_years": int(job.get("experience_years", 0) or 0),
        "company_size":     int(job.get("company_size", 0) or 0),
        "sponsors_visa":    int(bool(job.get("sponsors_visa", False))),
        "industry":         str(job.get("industry", "")),
        "remote":           int(bool(job.get("remote", False))),
        "url":              str(job.get("url", "")),
        "posted_date":      str(job.get("posted_date", "") or ""),
    }
    with get_connection() as conn:
        conn.execute(sql, row)


def seed_from_parquet(parquet_path: Path) -> int:
    """
    Load parquet snapshot into SQLite (first-run only).
    Returns number of rows inserted.
    """
    if not parquet_path.exists():
        logger.warning(f"Parquet snapshot not found at {parquet_path} — skipping seed")
        return 0

    df = pd.read_parquet(parquet_path)
    if df.empty:
        return 0

    sql = """
        INSERT OR IGNORE INTO jobs
            (job_id, title, company, location, salary_min, salary_max,
             description, skills, job_type, experience_years, company_size,
             sponsors_visa, industry, remote, url, posted_date)
        VALUES
            (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    def _to_bool_int(val):
        if isinstance(val, bool):
            return int(val)
        try:
            return int(bool(val))
        except Exception:
            return 0

    rows = [
        (
            str(r.get("job_id", "")),
            str(r.get("title", "")),
            str(r.get("company", "")),
            str(r.get("location", "")),
            float(r.get("salary_min", 0) or 0),
            float(r.get("salary_max", 0) or 0),
            str(r.get("description", "")),
            str(r.get("skills", "")),
            str(r.get("job_type", "full-time")).lower(),
            int(r.get("experience_years", 0) or 0),
            int(r.get("company_size", 0) or 0),
            _to_bool_int(r.get("sponsors_visa", False)),
            str(r.get("industry", "")),
            _to_bool_int(r.get("remote", False)),
            str(r.get("url", "")),
            str(r.get("posted_date", "") or ""),
        )
        for r in df.to_dict(orient="records")
    ]

    with get_connection() as conn:
        conn.executemany(sql, rows)

    logger.info(f"Seeded {len(rows):,} rows from parquet into SQLite")
    return len(rows)


def as_dataframe() -> pd.DataFrame:
    """Return all jobs as a DataFrame for analytics."""
    with get_connection() as conn:
        return pd.read_sql_query("SELECT * FROM jobs", conn)
