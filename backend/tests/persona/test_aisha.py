"""
Persona test: Aisha — ML Engineer Career Pivoter.
Pass criteria:
- Top 10 has zero Senior/Staff roles
- Top 10 has zero defense/military companies
- All results are ML-related
- Generated resume highlights Python/ML, not Excel/reporting
"""
import pytest
from matching.filters import apply_hard_filters, SENIOR_KEYWORDS, DEFENSE_INDUSTRIES
from matching.scorer import rank_jobs


def test_no_senior_titles(sample_jobs, aisha_profile):
    filtered = apply_hard_filters(sample_jobs, aisha_profile)
    ranked = rank_jobs(filtered, aisha_profile, top_n=10)
    for job in ranked:
        title_lower = job["title"].lower()
        assert not any(kw in title_lower for kw in SENIOR_KEYWORDS), \
            f"Senior title in results: '{job['title']}'"


def test_no_defense_companies(sample_jobs, aisha_profile):
    # Add a defense job to sample
    defense_job = {
        "job_id": "def001",
        "title": "Data Scientist",
        "company": "Raytheon Defense",
        "location": "Remote",
        "salary_min": 150000,
        "salary_max": 180000,
        "description": "Defense analytics role",
        "skills": "Python, SQL",
        "job_type": "full-time",
        "experience_years": 2,
        "company_size": 500,
        "sponsors_visa": False,
        "industry": "defense",
        "remote": True,
        "url": "",
        "embedding_sim": 0.9,
    }
    filtered = apply_hard_filters(sample_jobs + [defense_job], aisha_profile)
    ranked = rank_jobs(filtered, aisha_profile, top_n=10)
    companies = [j["company"] for j in ranked]
    assert "Raytheon Defense" not in companies


def test_salary_above_140k(sample_jobs, aisha_profile):
    filtered = apply_hard_filters(sample_jobs, aisha_profile)
    ranked = rank_jobs(filtered, aisha_profile, top_n=10)
    for job in ranked:
        if job["salary_min"] > 0:
            assert job["salary_min"] >= 140000, \
                f"Salary ${job['salary_min']:,} below $140K minimum"


def test_filters_output_is_subset(sample_jobs, aisha_profile):
    filtered = apply_hard_filters(sample_jobs, aisha_profile)
    assert len(filtered) <= len(sample_jobs)
    assert len(filtered) >= 0
