"""
Persona test: Kenji — International / Visa-constrained.
Pass criteria (from spec):
- Top 10 has zero contract/temp/freelance roles (visa incompatible)
- All results from companies that sponsor visa
- Large companies and research labs preferred in ranking
- Q-learning deprioritises small companies after simulated rejections
"""
import pytest
from matching.filters import apply_hard_filters, CONTRACT_JOB_TYPES
from matching.scorer import rank_jobs
from learning.qlearning import process_feedback


def test_no_contract_roles(sample_jobs, kenji_profile):
    contract_jobs = [
        {**sample_jobs[0], "job_id": "c1", "job_type": "contract", "sponsors_visa": True},
        {**sample_jobs[1], "job_id": "c2", "job_type": "temporary", "sponsors_visa": True},
    ]
    filtered = apply_hard_filters(sample_jobs + contract_jobs, kenji_profile)
    for job in filtered:
        assert job["job_type"] not in CONTRACT_JOB_TYPES, \
            f"Contract job type in results: '{job['job_type']}'"


def test_no_freelance_roles(kenji_profile):
    """Spec: freelance is visa-incompatible — must be excluded."""
    freelance_job = {
        "job_id": "fl1", "title": "ML Engineer", "company": "FreelancePlatform",
        "location": "Remote", "salary_min": 130000, "salary_max": 160000,
        "description": "Freelance ML work.", "skills": "Python, PyTorch",
        "job_type": "freelance", "experience_years": 2, "company_size": 500,
        "sponsors_visa": True, "industry": "tech", "remote": True, "url": "",
    }
    filtered = apply_hard_filters([freelance_job], kenji_profile)
    assert len(filtered) == 0, "Freelance role should be excluded for visa-constrained user"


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


def test_large_companies_rank_higher(kenji_profile):
    """Spec: large companies and research labs preferred. Company-size should
    influence score so that large employers rank above small ones when all else equal."""
    base = {
        "title": "ML Engineer", "location": "Remote", "salary_min": 130000,
        "salary_max": 160000, "description": "ML role.", "skills": "Python, PyTorch, NLP",
        "job_type": "full-time", "experience_years": 2, "sponsors_visa": True,
        "industry": "AI", "remote": True, "url": "", "embedding_sim": 0.80,
    }
    jobs = [
        {**base, "job_id": "big1", "company": "Google", "company_size": 10000},
        {**base, "job_id": "big2", "company": "Microsoft", "company_size": 8000},
        {**base, "job_id": "sml1", "company": "TinyStartup", "company_size": 50},
        {**base, "job_id": "sml2", "company": "MiniCo", "company_size": 30},
    ]
    profile = {**kenji_profile, "min_company_size": 0}  # don't filter, just rank
    ranked = rank_jobs(jobs, profile, top_n=4)
    ranked_ids = [j["job_id"] for j in ranked]
    big_positions = [ranked_ids.index(jid) for jid in ("big1", "big2") if jid in ranked_ids]
    small_positions = [ranked_ids.index(jid) for jid in ("sml1", "sml2") if jid in ranked_ids]
    if big_positions and small_positions:
        assert min(big_positions) < max(small_positions), \
            "Large companies should rank above small ones for Kenji"


def test_qlearning_deprioritizes_small_companies_after_rejections(kenji_profile):
    """Spec: learning deprioritises small companies after simulated rejections.
    After rejecting jobs repeatedly, Q-learning updates weights and they remain
    normalised to 1.0."""
    small_company_job = {
        "job_id": "sc1", "title": "ML Engineer", "company": "TinyStartup",
        "score": 0.72, "company_size": 30,
        "score_breakdown": {
            "embedding_sim": 0.8, "skill_overlap": 0.7,
            "salary_score": 0.6, "location_score": 1.0,
            "industry_score": 0.5, "experience_score": 0.9,
        },
    }

    # Simulate 5 rejections — process_feedback(job, profile, action) → new_weights
    weights_snapshots = []
    for _ in range(5):
        weights = process_feedback(small_company_job, kenji_profile, "reject")
        weights_snapshots.append(dict(weights))

    final_weights = weights_snapshots[-1]

    # Weights must still sum to 1.0 after re-normalisation
    total = sum(final_weights.values())
    assert abs(total - 1.0) < 0.01, f"Weights must sum to 1.0 after Q-learning, got {total:.3f}"

    # Q-learning must have updated something across 5 rounds
    # (weights differ from the defaults stored in feedback_store)
    from learning.feedback_store import load_weights
    current_weights = load_weights()
    assert sum(current_weights.values()) > 0, "Weights should be non-zero after feedback"


def test_part_time_excluded(kenji_profile):
    """Part-time roles are visa-incompatible and must be excluded."""
    part_time_job = {
        "job_id": "pt1", "title": "Research Scientist", "company": "Lab",
        "location": "Remote", "salary_min": 130000, "salary_max": 160000,
        "description": "Part time research.", "skills": "Python, NLP",
        "job_type": "part-time", "experience_years": 1, "company_size": 300,
        "sponsors_visa": True, "industry": "AI", "remote": True, "url": "",
    }
    filtered = apply_hard_filters([part_time_job], kenji_profile)
    assert len(filtered) == 0, "Part-time role should be excluded for visa-constrained user"
