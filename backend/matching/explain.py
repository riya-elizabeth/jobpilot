"""
Generate human-readable "Why ranked here" explanations from scorer breakdown.
Used for the Explain feature (Core Capability — Signature Deliverable).
"""


def _build_reasons(job: dict, profile: dict) -> list[str]:
    breakdown = job.get("score_breakdown", {})
    matched_skills = job.get("matched_skills", [])  # already properly cased from scorer
    reasons = []

    # Skill overlap
    skill_pct = int(breakdown.get("skill_overlap", 0) * 100)
    if matched_skills:
        skills_str = ", ".join(matched_skills[:6])
        reasons.append(f"**{skill_pct}% skill match** — you have {skills_str}")
    elif skill_pct > 0:
        reasons.append(f"**{skill_pct}% skill overlap** with the job requirements")

    # Location / remote
    location_sc = breakdown.get("location_score", 0)
    if job.get("remote"):
        reasons.append("**Remote role** — matches your work preference")
    elif location_sc >= 1.0:
        reasons.append(f"**Location match** — role is in {job.get('location', 'your preferred area')}")
    elif location_sc >= 0.5:
        reasons.append("**US-based role** — within your target geography")

    # Salary
    salary_sc = breakdown.get("salary_score", 0)
    job_salary = float(job.get("salary_min", 0) or 0)
    user_salary = float(profile.get("salary_min", 0))
    if job_salary > 0 and user_salary > 0:
        if salary_sc > 0:
            reasons.append(
                f"**Salary ${job_salary:,.0f}** meets your ${user_salary:,.0f} target"
            )
        else:
            reasons.append(
                f"**Salary ${job_salary:,.0f}** is below your ${user_salary:,.0f} target"
            )

    # Industry preference
    industry_sc = breakdown.get("industry_score", 0)
    if industry_sc >= 1.0 and job.get("industry"):
        reasons.append(f"**Industry match** — {job['industry']} is in your preferred list")

    # Semantic similarity
    embedding_sim = breakdown.get("embedding_sim", 0)
    if embedding_sim >= 0.85:
        reasons.append("**Strong semantic match** — your profile closely aligns with this role")
    elif embedding_sim >= 0.70:
        reasons.append("**Good semantic match** — your background aligns with this role")

    return reasons


def generate_explanation_bullets(job: dict, profile: dict) -> list[str]:
    reasons = _build_reasons(job, profile)
    if not reasons:
        return ["Matched based on overall profile similarity."]
    return reasons


def generate_explanation(job: dict, profile: dict) -> str:
    reasons = _build_reasons(job, profile)
    if not reasons:
        return "Matched based on overall profile similarity."
    return "Ranked here because: " + ". ".join(reasons) + "."


def generate_flag(job: dict, profile: dict) -> str | None:
    flags = []
    job_exp = int(job.get("experience_years", 0) or 0)
    user_exp = int(profile.get("max_experience_years", 0))
    if job_exp > user_exp:
        flags.append(f"requires {job_exp}yr experience (you have {user_exp}yr)")

    if profile.get("needs_visa"):
        visa_signal = job.get("visa_signal", "unknown")
        if visa_signal == "positive":
            flags.append("sponsors visa (e.g. H-1B) — mentioned in description")
        else:
            flags.append("sponsorship not confirmed in description")

    return "Note: " + "; ".join(flags) + "." if flags else None
