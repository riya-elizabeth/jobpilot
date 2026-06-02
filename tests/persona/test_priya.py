"""
Persona test: Priya — Experienced / Niche constraints.
Pass criteria:
- Top 10 has zero Junior/Entry titles
- Top 10 has zero <100-employee companies
- Salary >= $200K
"""
import pytest
from matching.filters import apply_hard_filters, JUNIOR_KEYWORDS
from matching.scorer import rank_jobs


def test_no_junior_titles(sample_jobs, priya_profile):
    filtered = apply_hard_filters(sample_jobs, priya_profile)
    ranked = rank_jobs(filtered, priya_profile, top_n=10)
    for job in ranked:
        title_lower = job["title"].lower()
        assert not any(kw in title_lower for kw in JUNIOR_KEYWORDS), \
            f"Junior title in results: '{job['title']}'"


def test_no_small_companies(sample_jobs, priya_profile):
    filtered = apply_hard_filters(sample_jobs, priya_profile)
    ranked = rank_jobs(filtered, priya_profile, top_n=10)
    for job in ranked:
        size = job.get("company_size", 0)
        if size > 0:
            assert size >= 100, f"Small company: '{job['company']}' size={size}"


def test_salary_above_200k(sample_jobs, priya_profile):
    filtered = apply_hard_filters(sample_jobs, priya_profile)
    ranked = rank_jobs(filtered, priya_profile, top_n=10)
    for job in ranked:
        if job["salary_min"] > 0:
            assert job["salary_min"] >= 200000
