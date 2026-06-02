"""
Generate human-readable "Why ranked here" explanations from scorer breakdown.
Used for the Explain feature (Core Capability — Signature Deliverable).
"""


def generate_explanation(job: dict, profile: dict) -> str:
    """
    Build an explanation string from the job's score_breakdown.

    Example output:
    "Ranked here because: 85% skill match (Python, PyTorch, SQL). Remote role.
     Salary $155K above your $140K target. Preferred industry (tech)."
    """
    breakdown = job.get("score_breakdown", {})
    matched_skills = job.get("matched_skills", [])
    reasons = []

    # Skill overlap
    skill_pct = int(breakdown.get("skill_overlap", 0) * 100)
    if matched_skills:
        skills_str = ", ".join(matched_skills[:5])
        reasons.append(f"{skill_pct}% skill match ({skills_str})")
    elif skill_pct > 0:
        reasons.append(f"{skill_pct}% skill overlap")

    # Location
    location_sc = breakdown.get("location_score", 0)
    if job.get("remote"):
        reasons.append("Remote role")
    elif location_sc >= 1.0:
        reasons.append(f"Preferred location ({job.get('location', '')})")
    elif location_sc >= 0.5:
        reasons.append("US-based role")

    # Salary
    salary_sc = breakdown.get("salary_score", 0)
    job_salary = float(job.get("salary_min", 0) or 0)
    user_salary = float(profile.get("salary_min", 0))
    if job_salary > 0 and user_salary > 0:
        if salary_sc > 0:
            reasons.append(f"Salary ${job_salary:,.0f} above your ${user_salary:,.0f} target")
        else:
            reasons.append(f"Salary ${job_salary:,.0f} (below your ${user_salary:,.0f} target)")

    # Industry
    industry_sc = breakdown.get("industry_score", 0)
    if industry_sc >= 1.0 and job.get("industry"):
        reasons.append(f"Preferred industry ({job['industry']})")

    # Semantic match
    embedding_sim = breakdown.get("embedding_sim", 0)
    if embedding_sim >= 0.85:
        reasons.append("Strong profile-to-job semantic match")
    elif embedding_sim >= 0.70:
        reasons.append("Good profile-to-job semantic match")

    if not reasons:
        return "Matched based on overall profile similarity."

    return "Ranked here because: " + ". ".join(reasons) + "."


def generate_flag(job: dict, profile: dict) -> str | None:
    """
    Return a warning flag if the job has any potential concern.
    e.g. "Note: requires 5yr ML experience (you have 3yr)"
    """
    flags = []
    job_exp = int(job.get("experience_years", 0) or 0)
    user_exp = int(profile.get("max_experience_years", 0))
    if job_exp > user_exp:
        flags.append(f"requires {job_exp}yr experience (you have {user_exp}yr)")

    if not job.get("sponsors_visa") and profile.get("needs_visa"):
        flags.append("visa sponsorship not confirmed")

    return "Note: " + "; ".join(flags) + "." if flags else None
