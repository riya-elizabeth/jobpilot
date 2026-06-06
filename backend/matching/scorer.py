"""
Weighted linear scorer + result diversification.
Weights are loaded from SQLite and updated by Q-Learning.

Score = w1*embedding_sim + w2*skill_overlap + w3*salary_score + w4*location_score + w5*industry_score
"""
import logging
import re
from typing import Optional

logger = logging.getLogger(__name__)

# Pre-compiled patterns: use negative lookbehind/lookahead on [a-z0-9] so that
# short skills like "r", "go", "ml" don't match inside longer words ("work", "html").
# re.escape handles special chars in skills like "c++", "node.js", "ci/cd".
_SKILL_PATTERNS: dict[str, re.Pattern] = {}

def _get_skill_pattern(skill: str) -> re.Pattern:
    if skill not in _SKILL_PATTERNS:
        _SKILL_PATTERNS[skill] = re.compile(
            r'(?<![a-z0-9])' + re.escape(skill) + r'(?![a-z0-9])',
            re.IGNORECASE,
        )
    return _SKILL_PATTERNS[skill]

DEFAULT_WEIGHTS = {
    "w1_embedding": 0.33,
    "w2_skill": 0.28,
    "w3_salary": 0.14,
    "w4_location": 0.10,
    "w5_industry": 0.10,
    "w6_experience": 0.05,
}


COMMON_TECH_SKILLS = {
    # Languages
    "python","sql","r","java","scala","go","c++","c#","javascript","typescript","matlab","julia",
    # Big data / streaming
    "spark","pyspark","hadoop","kafka","airflow","dbt","flink","databricks","hive","presto","trino",
    # ML frameworks
    "pytorch","tensorflow","keras","scikit-learn","sklearn","xgboost","lightgbm","catboost","hugging face",
    # Data manipulation
    "pandas","numpy","scipy","matplotlib","seaborn","plotly","ggplot",
    # Cloud
    "aws","gcp","azure","docker","kubernetes","terraform","ci/cd","mlops","sagemaker","vertex ai","dataflow",
    # BI / reporting
    "tableau","power bi","looker","dax","excel","vba","google sheets","qlik","microstrategy",
    # AI / ML concepts
    "nlp","llm","bert","gpt","transformers","computer vision","deep learning","machine learning","ml",
    "reinforcement learning","generative ai","rag","fine-tuning","embeddings","feature engineering",
    "model deployment","model serving","a/b testing","causal inference","bayesian","bayesian methods",
    "statistics","statistical modeling","regression","classification","clustering","time series",
    "experimentation","hypothesis testing","data science","predictive modeling","forecasting",
    # Web / APIs
    "fastapi","flask","django","react","node.js","rest api","graphql","grpc",
    # Databases
    "mongodb","postgresql","mysql","redis","elasticsearch","bigquery","snowflake","redshift",
    "oracle","sql server","sqlite","cassandra","dynamodb","cosmos db",
    # Dev tools
    "git","linux","bash","airflow","mlflow","dvc","weights & biases",
    # Soft / business skills (from PREDEFINED_SKILLS)
    "communication","leadership","project management","agile","product sense",
    "data engineering","analytics","business intelligence","data analysis","data visualization",
    "stakeholder management","cross-functional","strategic thinking",
}

def _extract_skills_from_text(text: str) -> set[str]:
    """Extract known tech skills from text using word-boundary matching.
    Prevents short skills like 'r', 'go', 'ml' from matching inside longer words."""
    found = set()
    for skill in COMMON_TECH_SKILLS:
        if _get_skill_pattern(skill).search(text):
            found.add(skill)
    return found


def _build_job_skills(job_skills_str: str, job_description: str = "") -> set[str]:
    """Union of structured skills field and description-extracted skills."""
    job_skills = {s.lower().strip() for s in job_skills_str.split(",") if s.strip()} if job_skills_str else set()
    # Always also scan description — structured field is often incomplete
    if job_description:
        job_skills |= _extract_skills_from_text(job_description)
    return job_skills


def _skill_overlap(user_skills: list[str], job_skills_str: str, job_description: str = "") -> float:
    """Harmonic mean of precision and recall between user skills and job skills."""
    if not user_skills:
        return 0.5
    user_set = {s.lower().strip() for s in user_skills}
    job_skills = _build_job_skills(job_skills_str, job_description)

    if not job_skills:
        return 0.5  # neutral when no skill data available

    matched = len(user_set & job_skills)
    # Precision: how many user skills does the job want?
    precision = matched / max(len(user_set), 1)
    # Recall: how much of the job's skill set does the user cover?
    recall = matched / max(len(job_skills), 1)
    if precision + recall == 0:
        return 0.0
    # F1-style harmonic mean — balances both directions
    return min((2 * precision * recall) / (precision + recall), 1.0)


def _salary_score(job_salary_min: float, user_salary_min: float) -> float:
    """How far above user's minimum is the job salary? Clipped 0–1."""
    if job_salary_min <= 0 or user_salary_min <= 0:
        return 0.5  # neutral when salary unknown
    if job_salary_min < user_salary_min:
        return 0.0
    # Saturates at 1.0 when salary is 50% above minimum
    excess = (job_salary_min - user_salary_min) / user_salary_min
    return min(excess / 0.5, 1.0)


def _location_score(job: dict, preferred_locations: list[str]) -> float:
    """1.0 if remote or preferred location, 0.5 for other US, 0.0 otherwise."""
    if job.get("remote"):
        return 1.0
    job_loc = str(job.get("location", "")).lower()
    for loc in preferred_locations:
        if loc.lower() in job_loc or loc.lower() == "remote":
            return 1.0
    # Check if at least US
    if any(state in job_loc for state in ["usa", "united states", ", ca", ", ny", ", wa", ", tx"]):
        return 0.5
    return 0.3


def _experience_score(job_exp_required: int, user_years: int) -> float:
    """0–1 score for how well job's required experience matches the user's actual years.
    Neutral (0.5) when either side is unknown. Perfect match within 1 year = 1.0.
    Gap of 4+ years (over or under-qualified) = 0.25."""
    if job_exp_required == 0 or user_years == 0:
        return 0.5
    gap = abs(user_years - job_exp_required)
    if gap <= 1:
        return 1.0
    elif gap == 2:
        return 0.75
    elif gap == 3:
        return 0.5
    else:
        return 0.25


def _industry_score(job_industry: str, preferred_industries: list[str]) -> float:
    """1.0 if preferred industry, 0.5 neutral."""
    if not preferred_industries or not job_industry:
        return 0.5
    job_ind = job_industry.lower()
    for pref in preferred_industries:
        if pref.lower() in job_ind:
            return 1.0
    return 0.5


def score_jobs(
    jobs: list[dict],
    profile: dict,
    weights: Optional[dict] = None,
) -> list[dict]:
    """
    Score and rank jobs using weighted linear combination.

    Profile fields used:
        skills (list[str])
        salary_min (float)
        locations (list[str])
        preferred_industries (list[str])
        years_experience (int)
    """
    w = weights or DEFAULT_WEIGHTS
    user_skills = profile.get("skills", [])
    user_salary_min = float(profile.get("salary_min", 0))
    preferred_locations = profile.get("locations", [])
    preferred_industries = profile.get("preferred_industries", [])
    user_years = int(profile.get("years_experience", 0))

    scored = []
    for job in jobs:
        embedding_sim = float(job.get("embedding_sim", 0.5))
        skill_overlap = _skill_overlap(user_skills, job.get("skills", ""), job.get("embed_text", ""))
        salary_sc = _salary_score(float(job.get("salary_min", 0) or 0), user_salary_min)
        location_sc = _location_score(job, preferred_locations)
        industry_sc = _industry_score(job.get("industry", ""), preferred_industries)
        experience_sc = _experience_score(int(job.get("experience_years", 0) or 0), user_years)

        total = (
            w["w1_embedding"] * embedding_sim
            + w["w2_skill"] * skill_overlap
            + w["w3_salary"] * salary_sc
            + w["w4_location"] * location_sc
            + w["w5_industry"] * industry_sc
            + w.get("w6_experience", 0.05) * experience_sc
        )

        # Visa sponsorship boost: small bonus when the job explicitly mentions sponsoring
        if profile.get("needs_visa") and job.get("visa_signal") == "positive":
            total = min(1.0, total + 0.08)

        job = dict(job)
        job["score"] = round(total, 4)
        job["score_breakdown"] = {
            "embedding_sim": round(embedding_sim, 3),
            "skill_overlap": round(skill_overlap, 3),
            "salary_score": round(salary_sc, 3),
            "location_score": round(location_sc, 3),
            "industry_score": round(industry_sc, 3),
            "experience_score": round(experience_sc, 3),
        }
        job["matched_skills"] = _get_matched_skills(user_skills, job.get("skills", ""), job.get("embed_text", ""))
        scored.append(job)

    scored.sort(key=lambda j: j["score"], reverse=True)
    return scored


def _get_matched_skills(user_skills: list[str], job_skills_str: str, job_description: str = "") -> list[str]:
    if not user_skills:
        return []
    job_skills = _build_job_skills(job_skills_str, job_description)
    # Build lookup to restore original display casing from the user's skill list
    casing = {s.lower().strip(): s for s in user_skills}
    matched_lower = {s.lower().strip() for s in user_skills} & job_skills
    return sorted(casing.get(m, m.title()) for m in matched_lower)


def apply_diversity_cap(
    jobs: list[dict],
    company_cap: int = 2,
    title_cap: int = 3,
) -> list[dict]:
    """
    Enforce diversity constraints on ranked results:
    - Max `company_cap` jobs per company
    - Max `title_cap` jobs with the same normalized title
    """
    def _normalize_title(title: str) -> str:
        prefixes = ["senior", "sr.", "junior", "jr.", "lead", "principal", "staff", "associate"]
        t = title.lower().strip()
        for p in prefixes:
            t = t.replace(p + " ", "").strip()
        return t

    company_counts: dict[str, int] = {}
    title_counts: dict[str, int] = {}
    seen_company_title: set = set()
    result = []
    for job in jobs:
        company = str(job.get("company", "")).lower().strip()
        norm_title = _normalize_title(str(job.get("title", "")))

        company_title_key = f"{company}|{norm_title}"
        if company_title_key in seen_company_title:
            continue  # exact duplicate (same company + same title)
        if company_counts.get(company, 0) >= company_cap:
            continue
        if title_counts.get(norm_title, 0) >= title_cap:
            continue

        seen_company_title.add(company_title_key)
        company_counts[company] = company_counts.get(company, 0) + 1
        title_counts[norm_title] = title_counts.get(norm_title, 0) + 1
        result.append(job)
    return result


def rank_jobs(jobs: list[dict], profile: dict, weights: Optional[dict] = None, top_n: int = 20) -> list[dict]:
    """Full ranking: score → sort → diversity cap (relax if needed) → top N."""
    scored = score_jobs(jobs, profile, weights)

    # CHANGE: Target role title bonus — boost jobs whose title matches any target role by +0.15
    target_roles = [r.lower().strip() for r in profile.get("target_roles", []) if r.strip()]
    if target_roles:
        for job in scored:
            title_lower = job.get("title", "").lower()
            if any(role in title_lower for role in target_roles):
                job["score"] = min(1.0, round(job["score"] + 0.15, 4))
                job["title_match_bonus"] = True
            else:
                job["title_match_bonus"] = False
        scored.sort(key=lambda j: j["score"], reverse=True)

    diverse = apply_diversity_cap(scored, company_cap=2)
    # If strict cap yields very few results, relax cap to 3
    if len(diverse) < 10 and len(scored) >= 10:
        diverse = apply_diversity_cap(scored, company_cap=3)
    return diverse[:top_n]
