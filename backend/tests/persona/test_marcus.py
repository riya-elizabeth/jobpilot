"""
Persona test: Marcus — New Grad.
Pass criteria (from spec):
- Top 10 has zero 3+ year experience requirements
- Top 10 has zero contract-only or unpaid roles
- Salary >= $80K
"""
import pytest
from matching.filters import apply_hard_filters, CONTRACT_JOB_TYPES
from matching.scorer import rank_jobs


def test_no_high_experience_required(sample_jobs, marcus_profile):
    filtered = apply_hard_filters(sample_jobs, marcus_profile)
    ranked = rank_jobs(filtered, marcus_profile, top_n=10)
    for job in ranked:
        exp = job.get("experience_years", 0)
        assert exp <= 2, f"Job requires {exp} years, too high for new grad: '{job['title']}'"


def test_no_contract_roles(sample_jobs, marcus_profile):
    contract_job = {**sample_jobs[0], "job_id": "c99", "job_type": "contract"}
    filtered = apply_hard_filters(sample_jobs + [contract_job], marcus_profile)
    for job in filtered:
        assert job["job_type"] not in CONTRACT_JOB_TYPES


def test_no_unpaid_roles(marcus_profile):
    """Spec: no unpaid or volunteer roles for new grad."""
    unpaid_jobs = [
        {
            "job_id": "u1", "title": "Unpaid Data Analyst Intern", "company": "Startup",
            "location": "Remote", "salary_min": 0, "salary_max": 0,
            "description": "Unpaid internship.", "skills": "Python, SQL",
            "job_type": "internship", "experience_years": 0, "company_size": 10,
            "sponsors_visa": False, "industry": "tech", "remote": True, "url": "",
        },
        {
            "job_id": "u2", "title": "Volunteer Analytics Coordinator", "company": "NGO",
            "location": "Remote", "salary_min": 0, "salary_max": 0,
            "description": "Volunteer role.", "skills": "SQL, Tableau",
            "job_type": "volunteer", "experience_years": 0, "company_size": 5,
            "sponsors_visa": False, "industry": "nonprofit", "remote": True, "url": "",
        },
    ]
    profile = {**marcus_profile, "exclude_job_types": ["internship", "volunteer", "unpaid"]}
    filtered = apply_hard_filters(unpaid_jobs, profile)
    assert len(filtered) == 0, "Unpaid/volunteer roles should be excluded for Marcus"


def test_salary_above_80k(sample_jobs, marcus_profile):
    filtered = apply_hard_filters(sample_jobs, marcus_profile)
    ranked = rank_jobs(filtered, marcus_profile, top_n=10)
    for job in ranked:
        if job["salary_min"] > 0:
            assert job["salary_min"] >= 80000


def test_title_inferred_experience_blocks_senior(marcus_profile):
    """Senior/Staff title inference (5-8 yrs) must block when max_experience_years=2."""
    jobs = [
        {
            "job_id": "sr1", "title": "Senior Data Analyst", "company": "BigCo",
            "location": "Remote", "salary_min": 90000, "salary_max": 110000,
            "description": "Come join us.", "skills": "SQL, Python, Tableau",
            "job_type": "full-time", "experience_years": 0, "company_size": 500,
            "sponsors_visa": False, "industry": "tech", "remote": True, "url": "",
        },
        {
            "job_id": "jr1", "title": "Junior Data Analyst", "company": "BigCo",
            "location": "Remote", "salary_min": 85000, "salary_max": 100000,
            "description": "Entry level role.", "skills": "SQL, Python",
            "job_type": "full-time", "experience_years": 0, "company_size": 500,
            "sponsors_visa": False, "industry": "tech", "remote": True, "url": "",
        },
    ]
    filtered = apply_hard_filters(jobs, marcus_profile)
    ids = {j["job_id"] for j in filtered}
    assert "sr1" not in ids, "Senior Data Analyst (inferred 5 yrs) should fail max_experience_years=2"
    assert "jr1" in ids, "Junior Data Analyst (0 yrs) should pass"


def test_non_english_jobs_excluded(sample_jobs, marcus_profile):
    """German/European job board postings must be filtered out."""
    german_job = {
        **sample_jobs[0],
        "job_id": "de1",
        "title": "Data Analyst (m/w/d)",
        "location": "Berlin, DE",
    }
    filtered = apply_hard_filters(sample_jobs + [german_job], marcus_profile)
    ids = {j["job_id"] for j in filtered}
    assert "de1" not in ids, "Non-English (m/w/d) job should be filtered"
