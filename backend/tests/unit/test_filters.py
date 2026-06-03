"""Unit tests for hard filter logic."""
import pytest
from matching.filters import apply_hard_filters


def make_job(**kwargs):
    defaults = {
        "title": "Data Scientist",
        "company": "Google",
        "location": "Remote",
        "salary_min": 150000,
        "salary_max": 200000,
        "skills": "Python, SQL, PyTorch",
        "job_type": "full-time",
        "experience_years": 2,
        "company_size": 500,
        "sponsors_visa": True,
        "industry": "tech",
        "remote": True,
        "url": "https://example.com",
    }
    defaults.update(kwargs)
    return defaults


def base_profile(**kwargs):
    defaults = {
        "salary_min": 100000,
        "locations": ["remote"],
        "max_experience_years": 5,
        "min_company_size": 0,
        "needs_visa": False,
        "excluded_industries": [],
        "exclude_senior": False,
        "exclude_junior": False,
        "require_full_time": False,
    }
    defaults.update(kwargs)
    return defaults


def test_salary_filter_excludes_low_paying():
    jobs = [make_job(salary_min=70000)]
    result = apply_hard_filters(jobs, base_profile(salary_min=100000))
    assert len(result) == 0


def test_salary_filter_passes_above_min():
    jobs = [make_job(salary_min=120000)]
    result = apply_hard_filters(jobs, base_profile(salary_min=100000))
    assert len(result) == 1


def test_seniority_exclude_senior_aisha():
    """Aisha: no Senior/Staff titles."""
    jobs = [
        make_job(title="Senior ML Engineer"),
        make_job(title="ML Engineer"),
        make_job(title="Staff Data Scientist"),
    ]
    result = apply_hard_filters(jobs, base_profile(exclude_senior=True))
    assert len(result) == 1
    assert result[0]["title"] == "ML Engineer"


def test_seniority_exclude_junior_priya():
    """Priya: no Junior titles."""
    jobs = [
        make_job(title="Junior Data Analyst"),
        make_job(title="Senior ML Engineer"),
    ]
    result = apply_hard_filters(jobs, base_profile(exclude_junior=True))
    assert len(result) == 1
    assert result[0]["title"] == "Senior ML Engineer"


def test_visa_filter_kenji():
    """Kenji: needs visa, contract roles excluded, non-sponsors excluded."""
    jobs = [
        make_job(job_type="contract", sponsors_visa=True),   # fails: contract
        make_job(job_type="full-time", sponsors_visa=False),  # fails: no sponsor
        make_job(job_type="full-time", sponsors_visa=True),   # passes
    ]
    result = apply_hard_filters(jobs, base_profile(needs_visa=True))
    assert len(result) == 1


def test_company_size_filter_priya():
    """Priya: min company size 100."""
    jobs = [
        make_job(company_size=50),   # fails
        make_job(company_size=100),  # passes
        make_job(company_size=500),  # passes
    ]
    result = apply_hard_filters(jobs, base_profile(min_company_size=100))
    assert len(result) == 2


def test_industry_exclusion_aisha():
    """Aisha: no defense companies."""
    jobs = [
        make_job(industry="defense"),
        make_job(industry="tech"),
    ]
    result = apply_hard_filters(jobs, base_profile(excluded_industries=["defense"]))
    assert len(result) == 1
    assert result[0]["industry"] == "tech"


def test_experience_filter():
    """Jobs requiring much more experience than user has are excluded."""
    jobs = [
        make_job(experience_years=10),  # fails (user has 3yr, 10 > 3+2 buffer)
        make_job(experience_years=3),   # passes
    ]
    result = apply_hard_filters(jobs, base_profile(max_experience_years=3))
    assert len(result) == 1


def test_all_pass_clean_profile():
    """A perfectly matching job should pass all filters."""
    job = make_job()
    result = apply_hard_filters([job], base_profile())
    assert len(result) == 1
