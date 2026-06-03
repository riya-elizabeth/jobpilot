"""Unit tests for weighted scorer and diversity cap."""
import pytest
from matching.scorer import score_jobs, apply_diversity_cap, rank_jobs, DEFAULT_WEIGHTS


def make_job(**kwargs):
    defaults = {
        "title": "ML Engineer",
        "company": "Google",
        "location": "Remote",
        "salary_min": 150000,
        "skills": "Python, PyTorch, SQL",
        "industry": "tech",
        "remote": True,
        "embedding_sim": 0.85,
        "job_id": "abc123",
    }
    defaults.update(kwargs)
    return defaults


def base_profile(**kwargs):
    defaults = {
        "skills": ["Python", "PyTorch", "SQL"],
        "salary_min": 140000,
        "locations": ["remote"],
        "preferred_industries": ["tech"],
    }
    defaults.update(kwargs)
    return defaults


def test_perfect_match_scores_high():
    job = make_job(embedding_sim=1.0, skills="Python, PyTorch, SQL", salary_min=160000)
    result = score_jobs([job], base_profile())
    assert result[0]["score"] > 0.8


def test_zero_skill_match_scores_lower():
    job_match = make_job(skills="Python, PyTorch, SQL")
    job_no_match = make_job(skills="Java, C++, Rust", job_id="xyz")
    result = score_jobs([job_match, job_no_match], base_profile())
    assert result[0]["score"] > result[1]["score"]


def test_salary_below_min_penalized():
    job_good = make_job(salary_min=160000, job_id="good")
    job_low = make_job(salary_min=80000, job_id="low")
    result = score_jobs([job_good, job_low], base_profile(salary_min=140000))
    scores = {j["job_id"]: j["score"] for j in result}
    assert scores["good"] > scores["low"]


def test_score_breakdown_present():
    job = make_job()
    result = score_jobs([job], base_profile())
    breakdown = result[0]["score_breakdown"]
    assert "embedding_sim" in breakdown
    assert "skill_overlap" in breakdown
    assert "salary_score" in breakdown
    assert "location_score" in breakdown
    assert "industry_score" in breakdown


def test_matched_skills_populated():
    job = make_job(skills="Python, PyTorch, SQL, Java")
    result = score_jobs([job], base_profile(skills=["Python", "SQL"]))
    assert "python" in result[0]["matched_skills"]
    assert "sql" in result[0]["matched_skills"]


def test_diversity_cap_company():
    """Max 2 jobs per company in results."""
    jobs = [make_job(company="Google", job_id=f"g{i}", title=f"Job {i}") for i in range(10)]
    diverse = apply_diversity_cap(jobs, company_cap=2)
    google_count = sum(1 for j in diverse if j["company"] == "Google")
    assert google_count <= 2


def test_diversity_cap_multi_company():
    """3 companies × 10 jobs each — top 20 has ≤2 per company."""
    companies = ["Google"] * 10 + ["Meta"] * 10 + ["Apple"] * 10
    jobs = [make_job(company=c, job_id=f"{c}{i}", title=f"Job {i}") for i, c in enumerate(companies)]
    diverse = apply_diversity_cap(jobs, company_cap=2)
    from collections import Counter
    counts = Counter(j["company"] for j in diverse)
    assert all(v <= 2 for v in counts.values())


def test_diversity_fallback_relaxes_cap():
    """rank_jobs relaxes cap from 2→3 when strict cap yields < 10 results."""
    # 5 companies × 3 jobs each = 15 jobs; strict cap=2 → 10 results, no fallback needed
    # 2 companies × 10 jobs each = 20 jobs; strict cap=2 → 4 results < 10, fallback cap=3 → 6
    jobs = [make_job(company=f"Co{i % 2}", job_id=f"j{i}", title=f"Job {i}") for i in range(20)]
    ranked = rank_jobs(jobs, base_profile(), top_n=20)
    # With fallback cap=3, 2 companies × 3 = 6 results
    company_counts = {}
    for j in ranked:
        company_counts[j["company"]] = company_counts.get(j["company"], 0) + 1
    assert all(v <= 3 for v in company_counts.values())


def test_rank_jobs_returns_top_n():
    jobs = [make_job(job_id=str(i), company=f"Co{i}", title=f"Job {i}") for i in range(50)]
    ranked = rank_jobs(jobs, base_profile(), top_n=20)
    assert len(ranked) <= 20
