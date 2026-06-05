"""
Job data ingestion pipeline.
Loads Kaggle CSV dataset + JSearch API (live or fixture).
Normalizes to a standard schema and saves to Parquet.
"""
import os
import json
import hashlib
import logging
import requests
import pandas as pd
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent.parent / "data"
USE_LIVE_API = os.getenv("USE_LIVE_API", "False").lower() == "true"
JSEARCH_API_KEY = os.getenv("JSEARCH_API_KEY", "")
SNAPSHOT_PATH = DATA_DIR / "jobs_snapshot.parquet"
FIXTURE_PATH = DATA_DIR / "jsearch_fixture.json"

JSEARCH_URL = "https://jsearch.p.rapidapi.com/search"
JSEARCH_HEADERS = {
    "X-RapidAPI-Key": JSEARCH_API_KEY,
    "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
}


def job_id(title: str, company: str, location: str) -> str:
    raw = f"{title.lower().strip()}{company.lower().strip()}{location.lower().strip()}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def normalize_kaggle(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize Kaggle postings dataset to standard schema."""
    col_map = {
        # Common Kaggle job dataset column names → standard names
        "job_title": "title",
        "company_name": "company",
        "job_location": "location",
        "min_amount": "salary_min",
        "max_amount": "salary_max",
        "job_description": "description",
        "job_type": "job_type",
        "job_posting_url": "url",
    }
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})

    # Ensure required columns exist with defaults
    required = {
        "title": "",
        "company": "",
        "location": "",
        "salary_min": 0.0,
        "salary_max": 0.0,
        "description": "",
        "skills": "",
        "job_type": "full-time",
        "experience_years": 0,
        "company_size": 0,
        "sponsors_visa": False,
        "industry": "",
        "remote": False,
        "url": "",
        # CHANGE: posted_date — Kaggle dataset has no date column; defaults to empty
        "posted_date": "",
    }
    for col, default in required.items():
        if col not in df.columns:
            df[col] = default

    # Derive remote from location string
    if "remote" not in df.columns or df["remote"].dtype == object:
        df["remote"] = df["location"].str.lower().str.contains("remote", na=False)

    # Ensure salary is numeric
    df["salary_min"] = pd.to_numeric(df["salary_min"], errors="coerce").fillna(0)
    df["salary_max"] = pd.to_numeric(df["salary_max"], errors="coerce").fillna(0)

    # Generate stable job IDs
    df["job_id"] = df.apply(
        lambda r: job_id(r["title"], r["company"], r["location"]), axis=1
    )

    return df[list(required.keys()) + ["job_id"]].drop_duplicates(subset="job_id")


def normalize_jsearch(jobs: list[dict]) -> pd.DataFrame:
    """Normalize JSearch API response to standard schema."""
    if not jobs:
        return pd.DataFrame()
    rows = []
    for j in jobs:
        rows.append({
            "title": j.get("job_title", ""),
            "company": j.get("employer_name", ""),
            "location": f"{j.get('job_city') or ''}, {j.get('job_country') or ''}".strip(", "),
            "salary_min": j.get("job_min_salary") or 0.0,
            "salary_max": j.get("job_max_salary") or 0.0,
            "description": j.get("job_description", ""),
            "skills": ", ".join(j.get("job_required_skills") or []),
            "job_type": (j.get("job_employment_type") or "FULLTIME").lower(),
            "experience_years": j.get("job_required_experience", {}).get(
                "required_experience_in_months", 0
            ) // 12,
            "company_size": 0,  # not in JSearch response
            "sponsors_visa": False,  # not reliably available
            "industry": j.get("employer_company_type", ""),
            "remote": j.get("job_is_remote", False),
            "url": j.get("job_apply_link", ""),
            # CHANGE: posted_date from JSearch UTC datetime, truncated to date string
            "posted_date": (j.get("job_posted_at_datetime_utc") or "")[:10],
        })
    df = pd.DataFrame(rows)
    df["job_id"] = df.apply(
        lambda r: job_id(r["title"], r["company"], r["location"]), axis=1
    )
    return df.drop_duplicates(subset="job_id")


def load_kaggle(csv_path: str) -> pd.DataFrame:
    logger.info(f"Loading Kaggle dataset from {csv_path}")
    df = pd.read_csv(csv_path, low_memory=False)
    logger.info(f"Loaded {len(df):,} rows")
    return normalize_kaggle(df)


def fetch_jsearch_live(queries: list[str], pages: int = 2) -> list[dict]:
    """Fetch fresh jobs from JSearch API. Consumes ~len(queries)*pages requests."""
    all_jobs = []
    for query in queries:
        for page in range(1, pages + 1):
            try:
                params = {"query": query, "page": page, "num_pages": 1}
                logger.info(f"JSearch API call: GET {JSEARCH_URL} params={params}")
                resp = requests.get(
                    JSEARCH_URL,
                    headers=JSEARCH_HEADERS,
                    params=params,
                    timeout=30,
                )
                resp.raise_for_status()
                data = resp.json().get("data", [])
                all_jobs.extend(data)
                logger.info(f"JSearch API response: {resp.status_code}, {len(data)} jobs for '{query}' page {page}")
            except Exception as e:
                logger.warning(f"JSearch fetch failed for '{query}' page {page}: {e}")
    return all_jobs


def fetch_jsearch(queries: list[str], pages: int = 2) -> pd.DataFrame:
    if USE_LIVE_API:
        raw = fetch_jsearch_live(queries, pages=pages)
        # Save to fixture for future offline use
        FIXTURE_PATH.parent.mkdir(exist_ok=True)
        with open(FIXTURE_PATH, "w") as f:
            json.dump(raw, f)
        logger.info(f"Saved {len(raw)} live JSearch jobs to fixture")
    else:
        if not FIXTURE_PATH.exists():
            logger.warning("JSearch fixture not found, skipping live jobs")
            return pd.DataFrame()
        with open(FIXTURE_PATH) as f:
            raw = json.load(f)
        logger.info(f"Loaded {len(raw)} jobs from JSearch fixture")
    return normalize_jsearch(raw)


def build_snapshot(kaggle_csv: str, jsearch_queries: list[str] | None = None) -> pd.DataFrame:
    """Build and save the full jobs snapshot to Parquet."""
    frames = [load_kaggle(kaggle_csv)]

    if jsearch_queries:
        jdf = fetch_jsearch(jsearch_queries)
        if not jdf.empty:
            frames.append(jdf)

    df = pd.concat(frames, ignore_index=True).drop_duplicates(subset="job_id")

    # Drop rows with no title or description
    df = df[(df["title"].str.strip() != "") & (df["description"].str.strip() != "")]

    DATA_DIR.mkdir(exist_ok=True)
    df.to_parquet(SNAPSHOT_PATH, index=False)
    logger.info(f"Snapshot saved: {len(df):,} jobs → {SNAPSHOT_PATH}")
    return df


if __name__ == "__main__":
    import sys
    kaggle_path = sys.argv[1] if len(sys.argv) > 1 else str(DATA_DIR / "kaggle_jobs.csv")
    queries = ["machine learning engineer", "data scientist", "software engineer", "data analyst"]
    build_snapshot(kaggle_path, queries)
