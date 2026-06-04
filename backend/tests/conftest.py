"""Shared pytest fixtures."""
import pytest
import pandas as pd


@pytest.fixture
def sample_jobs():
    return [
        {
            "job_id": f"job{i:03d}",
            "title": title,
            "company": company,
            "location": loc,
            "salary_min": sal,
            "salary_max": sal + 30000,
            "description": f"We are looking for a {title} with strong Python and ML skills.",
            "skills": skills,
            "job_type": "full-time",
            "experience_years": exp,
            "company_size": size,
            "sponsors_visa": visa,
            "industry": ind,
            "remote": remote,
            "url": f"https://example.com/job/{i}",
            "embedding_sim": 0.75 + (i * 0.01),
            "score_breakdown": {
                "embedding_sim": 0.75,
                "skill_overlap": 0.8,
                "salary_score": 0.6,
                "location_score": 1.0,
                "industry_score": 1.0,
            },
            "matched_skills": ["python", "sql"],
        }
        for i, (title, company, loc, sal, skills, exp, size, visa, ind, remote) in enumerate([
            ("ML Engineer", "Google", "Remote", 160000, "Python, PyTorch, TensorFlow", 2, 1000, True, "tech", True),
            ("Data Scientist", "Meta", "Menlo Park, CA", 150000, "Python, SQL, R, scikit-learn", 3, 500, True, "tech", False),
            ("Applied Scientist", "Amazon", "Seattle, WA", 155000, "Python, Machine Learning, AWS", 2, 2000, True, "tech", False),
            ("ML Engineer", "Apple", "Cupertino, CA", 170000, "Python, CoreML, Swift", 3, 3000, True, "tech", False),
            ("Data Scientist", "Stripe", "Remote", 145000, "Python, SQL, Statistics", 2, 200, True, "fintech", True),
            ("AI Engineer", "OpenAI", "San Francisco, CA", 200000, "Python, PyTorch, LLM", 3, 300, True, "AI", False),
            ("Research Scientist", "DeepMind", "Remote", 180000, "Python, TensorFlow, Research", 4, 500, True, "AI", True),
            ("Data Analyst", "Startup Inc", "Remote", 85000, "SQL, Python, Tableau", 1, 20, False, "tech", True),
            ("Senior ML Engineer", "Netflix", "Los Gatos, CA", 210000, "Python, Spark, ML", 5, 1200, True, "tech", False),
            ("Junior Data Scientist", "SmallCo", "Chicago, IL", 75000, "Python, R, Statistics", 0, 50, False, "retail", False),
        ])
    ]


@pytest.fixture
def aisha_profile():
    """Career pivoter — no Senior/Staff, no defense, all ML-related."""
    return {
        "name": "Aisha",
        "current_title": "Data Analyst",
        "skills": ["Python", "SQL", "pandas", "scikit-learn", "basic PyTorch"],
        "years_experience": 3,
        "education": "BS Statistics",
        "target_roles": ["ML Engineer", "Applied Scientist", "Data Scientist"],
        "salary_min": 140000,
        "locations": ["remote", "bay area"],
        "preferred_industries": ["tech"],
        "excluded_industries": ["defense", "military"],
        "min_company_size": 0,
        "needs_visa": False,
        "exclude_senior": True,
        "exclude_junior": False,
        "require_full_time": False,
        "max_experience_years": 4,  # dealbreaker: no 5+ yrs required
    }


@pytest.fixture
def marcus_profile():
    """New grad — no 3+ yr req, no contract roles."""
    return {
        "name": "Marcus",
        "current_title": "Student",
        "skills": ["Python", "R", "SQL", "Tableau", "PySpark", "NLP"],
        "years_experience": 0,
        "education": "MSBA, UC Davis, 2026",
        "target_roles": ["Data Analyst", "BI Analyst", "Junior Data Scientist"],
        "salary_min": 80000,
        "locations": ["remote", "usa"],
        "preferred_industries": ["tech", "healthcare"],
        "excluded_industries": [],
        "min_company_size": 0,
        "needs_visa": False,
        "exclude_senior": False,
        "exclude_junior": False,
        "require_full_time": True,
        "max_experience_years": 2,  # dealbreaker: no 3+ yrs required
    }


@pytest.fixture
def priya_profile():
    """Experienced / niche — no Junior, no small companies."""
    return {
        "name": "Priya",
        "current_title": "Senior Software Engineer",
        "skills": ["Java", "Python", "Kubernetes", "Kafka", "Spark", "TensorFlow", "AWS"],
        "years_experience": 7,
        "education": "MS Computer Science",
        "target_roles": ["ML Platform Engineer", "MLOps Engineer", "Senior ML Engineer"],
        "salary_min": 200000,
        "locations": ["nyc", "new york", "remote"],
        "preferred_industries": ["fintech", "tech"],
        "excluded_industries": [],
        "min_company_size": 100,
        "needs_visa": False,
        "exclude_senior": False,
        "exclude_junior": True,
        "require_full_time": True,
        "max_experience_years": 10,
    }


@pytest.fixture
def kenji_profile():
    """International / visa-constrained."""
    return {
        "name": "Kenji",
        "current_title": "MS Computer Science Student",
        "skills": ["Python", "C++", "PyTorch", "NLP", "Computer Vision"],
        "years_experience": 0,
        "education": "MS Computer Science",
        "target_roles": ["Research Scientist", "ML Engineer", "Applied Scientist"],
        "salary_min": 120000,
        "locations": ["usa", "remote"],
        "preferred_industries": ["tech", "AI", "research"],
        "excluded_industries": [],
        "min_company_size": 100,
        "needs_visa": True,
        "exclude_senior": False,
        "exclude_junior": False,
        "require_full_time": True,
        "max_experience_years": 3,  # fresh grad, no strict experience dealbreaker
    }
