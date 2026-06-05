"""
Persona test: Aisha — ML Engineer Career Pivoter.
Pass criteria (from spec):
- Top 10 has zero Senior/Staff roles
- Top 10 has zero defense/military companies
- All results are ML-related
- No 5+ years ML experience required (max_experience_years=4)
"""
import pytest
from matching.filters import apply_hard_filters, SENIOR_KEYWORDS, DEFENSE_INDUSTRIES
from matching.scorer import rank_jobs

ML_TITLE_KEYWORDS = {
    "ml", "machine learning", "data scientist", "data science",
    "applied scientist", "research scientist", "scientist",
    "ai", "artificial intelligence", "nlp",
    "analytics", "analyst", "deep learning",
}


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


def test_no_5plus_experience_required(sample_jobs, aisha_profile):
    """Spec: dealbreaker is no 5+ years ML experience required (max_experience_years=4)."""
    high_exp_jobs = [
        {**sample_jobs[0], "job_id": "hx1", "title": "ML Engineer", "experience_years": 5},
        {**sample_jobs[0], "job_id": "hx2", "title": "Data Scientist", "experience_years": 7},
        {**sample_jobs[0], "job_id": "hx3", "title": "Applied Scientist", "experience_years": 10},
    ]
    filtered = apply_hard_filters(sample_jobs + high_exp_jobs, aisha_profile)
    ids = {j["job_id"] for j in filtered}
    assert "hx1" not in ids, "5-yr experience job should be filtered (max=4)"
    assert "hx2" not in ids, "7-yr experience job should be filtered"
    assert "hx3" not in ids, "10-yr experience job should be filtered"


def test_senior_title_inferred_experience_blocked(aisha_profile):
    """Title inference: Senior roles imply 5 yrs → filtered when max_experience_years=4."""
    jobs = [
        {
            "job_id": "s1", "title": "Senior ML Engineer", "company": "TechCo",
            "location": "Remote", "salary_min": 160000, "salary_max": 200000,
            "description": "Great role.", "skills": "Python, ML",
            "job_type": "full-time", "experience_years": 0,
            "company_size": 500, "sponsors_visa": True,
            "industry": "tech", "remote": True, "url": "",
        },
        {
            "job_id": "m1", "title": "ML Engineer", "company": "TechCo",
            "location": "Remote", "salary_min": 150000, "salary_max": 180000,
            "description": "Great role.", "skills": "Python, ML",
            "job_type": "full-time", "experience_years": 0,
            "company_size": 500, "sponsors_visa": True,
            "industry": "tech", "remote": True, "url": "",
        },
    ]
    filtered = apply_hard_filters(jobs, aisha_profile)
    ids = {j["job_id"] for j in filtered}
    assert "s1" not in ids, "Senior ML Engineer (inferred 5 yrs) should be filtered when max=4"
    assert "m1" in ids, "Plain ML Engineer (no seniority) should pass"


def test_all_results_ml_related(sample_jobs, aisha_profile):
    """Spec: all returned results should be ML/data/AI related."""
    filtered = apply_hard_filters(sample_jobs, aisha_profile)
    ranked = rank_jobs(filtered, aisha_profile, top_n=10)
    for job in ranked:
        title_lower = job["title"].lower()
        assert any(kw in title_lower for kw in ML_TITLE_KEYWORDS), \
            f"Non-ML title in Aisha results: '{job['title']}'"


def test_defense_title_keywords_blocked(aisha_profile):
    """Clearance/defense keywords in title should be filtered even when industry field is empty."""
    defense_title_jobs = [
        {
            "job_id": "dt1", "title": "Data Scientist TS/SCI Clearance", "company": "SAIC",
            "location": "Remote", "salary_min": 150000, "salary_max": 180000,
            "description": "Requires active clearance.", "skills": "Python",
            "job_type": "full-time", "experience_years": 2, "company_size": 1000,
            "sponsors_visa": False, "industry": "", "remote": True, "url": "",
        },
    ]
    filtered = apply_hard_filters(defense_title_jobs, aisha_profile)
    assert len(filtered) == 0, "TS/SCI clearance title should be blocked by defense exclusion"
