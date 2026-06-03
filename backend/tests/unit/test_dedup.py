"""Unit tests for Bloom Filter deduplication."""
import pytest
from pipeline.dedup import JobBloomFilter, make_key, filter_new_jobs


def test_bloom_no_false_negatives():
    """Items that were added must always be detected."""
    bf = JobBloomFilter(capacity=1000, error_rate=0.01)
    keys = [f"item_{i}" for i in range(500)]
    for k in keys:
        bf.add(k)
    for k in keys:
        assert k in bf, f"False negative for '{k}'"


def test_bloom_new_item_not_detected():
    """A key never added should not be in the filter (with high probability)."""
    bf = JobBloomFilter(capacity=1000, error_rate=0.01)
    bf.add("seen_job")
    # Completely different key should not be present
    assert "unseen_job_xyz_12345" not in bf


def test_bloom_duplicate_job_blocked():
    """Same title+company+location should be blocked on second insert."""
    bf = JobBloomFilter(capacity=1000)
    key = make_key("Data Scientist", "Google", "Remote")
    bf.add(key)
    assert key in bf


def test_make_key_deterministic():
    """Same inputs always produce same key."""
    k1 = make_key("ML Engineer", "OpenAI", "San Francisco")
    k2 = make_key("ML Engineer", "OpenAI", "San Francisco")
    assert k1 == k2


def test_make_key_case_insensitive():
    """Keys are case-insensitive."""
    k1 = make_key("ml engineer", "openai", "san francisco")
    k2 = make_key("ML Engineer", "OpenAI", "San Francisco")
    assert k1 == k2


def test_filter_new_jobs_removes_duplicates():
    """filter_new_jobs should skip jobs already in the filter."""
    bf = JobBloomFilter(capacity=1000)
    jobs = [
        {"title": "Data Scientist", "company": "Meta", "location": "Remote"},
        {"title": "ML Engineer", "company": "Apple", "location": "Cupertino"},
        {"title": "Data Scientist", "company": "Meta", "location": "Remote"},  # dup
    ]
    new_jobs, skipped = filter_new_jobs(jobs, bf)
    assert len(new_jobs) == 2
    assert skipped == 1


def test_filter_new_jobs_all_new():
    """All unique jobs should pass through."""
    bf = JobBloomFilter(capacity=1000)
    jobs = [
        {"title": f"Job {i}", "company": "Company", "location": "NYC"}
        for i in range(10)
    ]
    new_jobs, skipped = filter_new_jobs(jobs, bf)
    assert len(new_jobs) == 10
    assert skipped == 0


def test_company_cap_in_top_results():
    """Top 20 results should contain at most 2 jobs per company (tested in test_scorer.py)."""
    # Covered comprehensively in tests/unit/test_scorer.py
    from matching.scorer import apply_diversity_cap
    companies = ["Google"] * 5 + ["Meta"] * 5 + ["Apple"] * 5
    titles = [f"Job {i}" for i in range(15)]
    jobs = [{"company": c, "title": t} for c, t in zip(companies, titles)]
    diverse = apply_diversity_cap(jobs, company_cap=2)
    company_counts = {}
    for j in diverse:
        company_counts[j["company"]] = company_counts.get(j["company"], 0) + 1
    assert all(v <= 2 for v in company_counts.values())
