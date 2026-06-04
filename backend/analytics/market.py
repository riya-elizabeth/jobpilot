"""
Market analytics from the full job snapshot.
Pre-computes aggregate insights: top skills (from descriptions), salary distribution,
US-only job locations, remote split.
"""
import logging
import re
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

SNAPSHOT_PATH = Path(__file__).parent.parent / "data" / "jobs_snapshot.parquet"

# Unambiguous tech skills to scan for in job descriptions.
# Single-letter / short tokens (r, go) excluded — too many false positives.
TECH_SKILLS = [
    "python", "sql", "java", "scala", "javascript", "typescript", "kotlin",
    "golang", "rust", "c++", "ruby",
    "spark", "pyspark", "kafka", "airflow", "dbt", "hadoop", "databricks",
    "snowflake", "bigquery", "redshift",
    "pytorch", "tensorflow", "scikit-learn", "xgboost", "lightgbm",
    "machine learning", "deep learning", "nlp", "llm", "computer vision",
    "pandas", "numpy",
    "tableau", "power bi", "looker", "excel",
    "aws", "gcp", "azure",
    "docker", "kubernetes", "git", "linux", "bash", "terraform",
    "postgresql", "mysql", "mongodb", "elasticsearch",
    "fastapi", "flask", "django", "react",
    "statistics",
]

US_STATES = {
    "AL","AK","AZ","AR","CA","CO","CT","DE","FL","GA","HI","ID","IL","IN",
    "IA","KS","KY","LA","ME","MD","MA","MI","MN","MS","MO","MT","NE","NV",
    "NH","NJ","NM","NY","NC","ND","OH","OK","OR","PA","RI","SC","SD","TN",
    "TX","UT","VT","VA","WA","WV","WI","WY","DC",
}


def _is_us_or_remote(loc: str) -> bool:
    loc = str(loc).strip()
    if re.search(r"(?i)remote", loc):
        return True
    if re.search(r"(?i)united states|, usa$|, us$", loc):
        return True
    m = re.search(r",\s*([A-Z]{2})$", loc)
    return bool(m and m.group(1) in US_STATES)


def load_snapshot() -> pd.DataFrame:
    if not SNAPSHOT_PATH.exists():
        logger.warning("Snapshot not found — returning empty DataFrame")
        return pd.DataFrame()
    return pd.read_parquet(SNAPSHOT_PATH)


def top_skills(df: pd.DataFrame, n: int = 20) -> list[dict]:
    """
    Count how many job descriptions mention each known tech skill.
    Uses description text because the Kaggle 'skills' column stores education/
    experience requirements rather than actual technology names.
    """
    if df.empty or "description" not in df.columns:
        return []
    desc = df["description"].fillna("").str.lower()
    counts = {}
    for skill in TECH_SKILLS:
        pattern = r"\b" + re.escape(skill) + r"\b"
        counts[skill] = int(desc.str.contains(pattern, regex=True).sum())
    top = sorted(counts.items(), key=lambda x: -x[1])
    top = [(s, c) for s, c in top if c > 0][:n]
    return [{"skill": s, "count": c} for s, c in top]


def salary_distribution(df: pd.DataFrame, bins: int = 8) -> list[dict]:
    """Return salary histogram (min salary, jobs above $20k only)."""
    if df.empty or "salary_min" not in df.columns:
        return []
    salaries = pd.to_numeric(df["salary_min"], errors="coerce").dropna()
    salaries = salaries[(salaries >= 20_000) & (salaries <= 300_000)]
    if salaries.empty:
        return []
    _, edges = pd.cut(salaries, bins=bins, retbins=True)
    result = []
    for i in range(len(edges) - 1):
        lo, hi = edges[i], edges[i + 1]
        label = f"${int(lo/1000)}K–${int(hi/1000)}K"
        count = int(((salaries >= lo) & (salaries < hi)).sum())
        result.append({"range": label, "count": count})
    return result


def jobs_by_location(df: pd.DataFrame, top_n: int = 15) -> list[dict]:
    """US cities + Remote only, top N by posting count."""
    if df.empty or "location" not in df.columns:
        return []
    locs = df["location"].dropna().str.strip().replace("", pd.NA).dropna()
    us_locs = locs[locs.apply(_is_us_or_remote)]
    # Normalise Remote variants to a single label
    us_locs = us_locs.str.replace(r"(?i)^remote.*", "Remote (any)", regex=True)
    counts = us_locs.value_counts().head(top_n)
    return [{"location": loc, "count": int(cnt)} for loc, cnt in counts.items()]


def remote_vs_onsite(df: pd.DataFrame) -> dict:
    if df.empty or "remote" not in df.columns:
        return {"remote": 0, "onsite": 0}
    # Also count jobs whose location string starts with "Remote"
    remote_flag = df["remote"].fillna(False).astype(bool)
    remote_loc = df["location"].fillna("").str.contains(r"(?i)^remote", regex=True)
    remote_count = int((remote_flag | remote_loc).sum())
    return {"remote": remote_count, "onsite": len(df) - remote_count}


def avg_salary(df: pd.DataFrame) -> float:
    if df.empty or "salary_min" not in df.columns:
        return 0.0
    vals = pd.to_numeric(df["salary_min"], errors="coerce").dropna()
    vals = vals[(vals >= 20_000) & (vals <= 300_000)]
    return round(float(vals.mean()), 0) if not vals.empty else 0.0


def compute_analytics(df: pd.DataFrame | None = None) -> dict:
    if df is None:
        df = load_snapshot()
    return {
        "total_jobs": len(df),
        "top_skills": top_skills(df),
        "salary_distribution": salary_distribution(df),
        "jobs_by_location": jobs_by_location(df),
        "remote_vs_onsite": remote_vs_onsite(df),
        "avg_salary": avg_salary(df),
    }
