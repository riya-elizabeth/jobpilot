"""
Persona test: Priya — Experienced / Niche constraints.
Pass criteria (from spec):
- Top 10 has zero Junior/Entry titles
- Top 10 has zero <100-employee companies (tiny startups)
- US-only (locations: nyc, remote)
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


def test_junior_title_explicitly_blocked(priya_profile):
    """Spec: no Junior titles even when experience_years=0 passes filter."""
    jobs = [
        {
            "job_id": "j1", "title": "Junior MLOps Engineer", "company": "BigCorp",
            "location": "New York, NY", "salary_min": 210000, "salary_max": 250000,
            "description": "Entry-level MLOps.", "skills": "Kubernetes, Python",
            "job_type": "full-time", "experience_years": 0, "company_size": 500,
            "sponsors_visa": True, "industry": "tech", "remote": False, "url": "",
        },
        {
            "job_id": "j2", "title": "MLOps Engineer", "company": "BigCorp",
            "location": "New York, NY", "salary_min": 210000, "salary_max": 250000,
            "description": "MLOps role.", "skills": "Kubernetes, Python",
            "job_type": "full-time", "experience_years": 5, "company_size": 500,
            "sponsors_visa": True, "industry": "tech", "remote": False, "url": "",
        },
    ]
    filtered = apply_hard_filters(jobs, priya_profile)
    ids = {j["job_id"] for j in filtered}
    assert "j1" not in ids, "Junior MLOps Engineer should be excluded"
    assert "j2" in ids, "Plain MLOps Engineer should pass"


def test_non_us_location_excluded(priya_profile):
    """Spec: US-only locations — non-US non-remote jobs must be filtered."""
    jobs = [
        {
            "job_id": "uk1", "title": "Senior ML Engineer", "company": "UKCorp",
            "location": "London, GB", "salary_min": 220000, "salary_max": 260000,
            "description": "UK role.", "skills": "Python, Spark, Kubernetes",
            "job_type": "full-time", "experience_years": 6, "company_size": 500,
            "sponsors_visa": True, "industry": "tech", "remote": False, "url": "",
        },
        {
            "job_id": "nyc1", "title": "Senior ML Engineer", "company": "NYCorp",
            "location": "New York, NY", "salary_min": 220000, "salary_max": 260000,
            "description": "NYC role.", "skills": "Python, Spark, Kubernetes",
            "job_type": "full-time", "experience_years": 6, "company_size": 500,
            "sponsors_visa": True, "industry": "tech", "remote": False, "url": "",
        },
    ]
    filtered = apply_hard_filters(jobs, priya_profile)
    ids = {j["job_id"] for j in filtered}
    assert "uk1" not in ids, "London job should be filtered — Priya wants NYC/remote only"
    assert "nyc1" in ids, "New York, NY job should pass"


def test_internship_title_excluded(priya_profile):
    """Intern titles should be blocked by exclude_junior=True."""
    intern_job = {
        "job_id": "int1", "title": "ML Research Internship", "company": "ResearchLab",
        "location": "New York, NY", "salary_min": 210000, "salary_max": 250000,
        "description": "Research internship.", "skills": "Python, TensorFlow",
        "job_type": "internship", "experience_years": 0, "company_size": 200,
        "sponsors_visa": True, "industry": "AI", "remote": False, "url": "",
    }
    filtered = apply_hard_filters([intern_job], priya_profile)
    assert len(filtered) == 0, "Internship should be excluded by exclude_junior"
