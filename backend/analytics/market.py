"""
Market analytics from the full job snapshot.
Pre-computes aggregate insights: top skills, salary distribution, jobs by location.
"""
import logging
from functools import lru_cache
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

SNAPSHOT_PATH = Path(__file__).parent.parent / "data" / "jobs_snapshot.parquet"


def load_snapshot() -> pd.DataFrame:
    if not SNAPSHOT_PATH.exists():
        logger.warning("Snapshot not found — returning empty DataFrame")
        return pd.DataFrame()
    return pd.read_parquet(SNAPSHOT_PATH)


def top_skills(df: pd.DataFrame, n: int = 20) -> list[dict]:
    """Return top N skills by frequency across all job postings."""
    if df.empty or "skills" not in df.columns:
        return []
    all_skills = (
        df["skills"]
        .dropna()
        .str.split(",")
        .explode()
        .str.strip()
        .str.lower()
        .replace("", pd.NA)
        .dropna()
    )
    counts = all_skills.value_counts().head(n)
    return [{"skill": skill, "count": int(count)} for skill, count in counts.items()]


def salary_distribution(df: pd.DataFrame, bins: int = 10) -> list[dict]:
    """Return salary histogram data (min salary, non-zero rows only)."""
    if df.empty or "salary_min" not in df.columns:
        return []
    salaries = df["salary_min"].dropna()
    salaries = salaries[salaries > 10000]  # filter out placeholder zeros
    if salaries.empty:
        return []
    hist, edges = pd.cut(salaries, bins=bins, retbins=True)
    counts = hist.value_counts(sort=False)
    result = []
    for i, (interval, count) in enumerate(zip(counts.index, counts.values)):
        result.append({
            "range": f"${int(edges[i]):,}–${int(edges[i+1]):,}",
            "count": int(count),
        })
    return result


def jobs_by_location(df: pd.DataFrame, top_n: int = 15) -> list[dict]:
    """Return job counts by location (top N locations)."""
    if df.empty or "location" not in df.columns:
        return []
    # Normalize: extract state/city from location strings
    locations = (
        df["location"]
        .dropna()
        .str.strip()
        .replace("", pd.NA)
        .dropna()
    )
    # Group "Remote" variants
    locations = locations.str.replace(
        r"(?i)remote.*", "Remote", regex=True
    )
    counts = locations.value_counts().head(top_n)
    return [{"location": loc, "count": int(cnt)} for loc, cnt in counts.items()]


def remote_vs_onsite(df: pd.DataFrame) -> dict:
    """Return split of remote vs on-site jobs."""
    if df.empty or "remote" not in df.columns:
        return {"remote": 0, "onsite": 0}
    remote_count = int(df["remote"].sum())
    return {"remote": remote_count, "onsite": len(df) - remote_count}


def compute_analytics(df: pd.DataFrame | None = None) -> dict:
    """Compute all market analytics. Pass df to avoid re-loading from disk."""
    if df is None:
        df = load_snapshot()
    return {
        "total_jobs": len(df),
        "top_skills": top_skills(df),
        "salary_distribution": salary_distribution(df),
        "jobs_by_location": jobs_by_location(df),
        "remote_vs_onsite": remote_vs_onsite(df),
    }
