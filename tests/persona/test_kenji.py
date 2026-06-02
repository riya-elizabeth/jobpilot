"""
Persona test: Kenji — International / Visa-constrained.
Pass criteria:
- Top 10 has zero contract/temp roles
- All companies sponsor visa (sponsors_visa=True)
- Large companies and research labs preferred
"""
import pytest
from matching.filters import apply_hard_filters, CONTRACT_JOB_TYPES
from matching.scorer import rank_jobs


def test_no_contract_roles(sample_jobs, kenji_profile):
    # Add contract roles
    contract_jobs = [
        {**sample_jobs[0], "job_id": "c1", "job_type": "contract", "sponsors_visa": True},
        {**sample_jobs[1], "job_id": "c2", "job_type": "temporary", "sponsors_visa": True},
    ]
    filtered = apply_hard_filters(sample_jobs + contract_jobs, kenji_profile)
    for job in filtered:
        assert job["job_type"] not in CONTRACT_JOB_TYPES, \
            f"Contract job type in results: '{job['job_type']}'"


def test_all_sponsor_visa(sample_jobs, kenji_profile):
    filtered = apply_hard_filters(sample_jobs, kenji_profile)
    for job in filtered:
        assert bool(job.get("sponsors_visa")), \
            f"Non-sponsor in results: '{job['company']}'"


def test_no_small_companies(sample_jobs, kenji_profile):
    filtered = apply_hard_filters(sample_jobs, kenji_profile)
    ranked = rank_jobs(filtered, kenji_profile, top_n=10)
    for job in ranked:
        size = job.get("company_size", 0)
        if size > 0:
            assert size >= 100, f"Small company in results: '{job['company']}' size={size}"
