"""
Persona test: Marcus — New Grad.
Pass criteria:
- Top 10 has zero 3+ year experience requirements
- Top 10 has zero contract-only roles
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


def test_salary_above_80k(sample_jobs, marcus_profile):
    filtered = apply_hard_filters(sample_jobs, marcus_profile)
    ranked = rank_jobs(filtered, marcus_profile, top_n=10)
    for job in ranked:
        if job["salary_min"] > 0:
            assert job["salary_min"] >= 80000
