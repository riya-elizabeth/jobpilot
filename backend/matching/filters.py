"""
Hard filter logic for multi-stage ranking pipeline.
A job that fails ANY filter is excluded entirely — not just downranked.
Handles all 4 test persona constraints.
"""

import html
import logging
import re

logger = logging.getLogger(__name__)


def _parse_experience_years(text: str) -> int:
    """Extract minimum required years of experience from full description text.
    Takes the lower bound when a range is given. Returns 0 if no pattern found."""
    if not text:
        return 0
    # Decode HTML entities (Kaggle descriptions contain &amp;nbsp; etc.)
    t = html.unescape(text).lower()
    patterns = [
        # "5-10 years experience" / "5 to 10 years of experience"
        r"(\d+)\s*(?:[-–]|to)\s*\d+\s*\+?\s*years?\'?\s+(?:of\s+)?(?:\w+\s+){0,6}experience",
        # "5+ years experience" / "5+ years of experience"
        r"(\d+)\s*\+\s*years?\'?\s+(?:of\s+)?(?:\w+\s+){0,6}experience",
        # "5 years experience" / "5 years of experience" / "5 years' experience"
        r"(\d+)\s*years?\'?\s+(?:of\s+)?(?:\w+\s+){0,4}experience",
        # "minimum [of] 5 years"
        r"minimum\s+(?:of\s+)?(\d+)\s*\+?\s*years?",
        # "at least 5 years"
        r"at\s+least\s+(\d+)\s*\+?\s*years?",
        # "experience: 5+ years" / "experience of 5 years"
        r"experience[:\s]+(?:of\s+)?(\d+)\s*\+?\s*years?",
        # "1+ years" standalone (common in bullet-point job requirements)
        r"(\d+)\s*\+\s*years?\b",
    ]
    found = []
    for pattern in patterns:
        for m in re.findall(pattern, t):
            val = int(m if isinstance(m, str) else m[0] if m else 0)
            if 1 <= val <= 30:
                found.append(val)
    return min(found) if found else 0


# Seniority keywords that indicate a role is above entry/mid level
SENIOR_KEYWORDS = {
    "senior",
    "staff",
    "principal",
    "director",
    "vp",
    "vice president",
    "head of",
    "lead",
}
# Seniority keywords that indicate a role is below experienced level
JUNIOR_KEYWORDS = {
    "junior",
    "entry",
    "entry-level",
    "associate",
    "intern",
    "internship",
    "trainee",
}
# Industries flagged as defense/military
DEFENSE_INDUSTRIES = {
    "defense",
    "defence",
    "military",
    "aerospace",
    "government contractor",
}
# Contract/temp job types (visa-incompatible)
CONTRACT_JOB_TYPES = {"contract", "temp", "temporary", "freelance", "part-time"}
# Non-English job title patterns — German/European job boards in the dataset
NON_ENGLISH_PATTERNS = re.compile(
    r"\(m/w/d\)|\(m/f/d\)|\(w/m/d\)|GmbH\b|AG\b|Vollzeit|Teilzeit|suchen\s|für\s",
    re.IGNORECASE,
)


def _title_contains(title: str, keywords: set[str]) -> bool:
    title_lower = title.lower()
    return any(kw in title_lower for kw in keywords)


def _normalize_job_type(job_type: str) -> str:
    return job_type.lower().strip()


_VISA_POSITIVE_RE = re.compile(
    r"\b(h[-\s]?1[-\s]?b|visa sponsorship|will sponsor|sponsor(?:ship)? available|"
    r"sponsor(?:s|ed)? (?:work )?visas?|opt[/ ]cpt|stem opt|sponsorship provided|"
    r"sponsorship offered|we sponsor)\b",
    re.IGNORECASE,
)
_VISA_NEGATIVE_RE = re.compile(
    r"\b(no (?:visa )?sponsorship|not (?:able )?to sponsor|cannot sponsor|"
    r"unable to sponsor|does? not sponsor|sponsorship (?:is )?not (?:available|offered|provided)|"
    r"must be (?:a )?(?:us|u\.s\.) citizen|"
    r"must be authorized to work in the (?:us|u\.s\.|united states)|"
    r"us citizens? (?:only|or permanent residents?)|"
    r"requires? (?:us|u\.s\.) (?:citizenship|work authorization)(?: without (?:visa )?sponsorship)?)\b",
    re.IGNORECASE,
)


def classify_visa_signal(text: str) -> str:
    """Return 'positive' | 'negative' | 'unknown' from job description text."""
    if not text:
        return "unknown"
    # Check negative first — explicit "no sponsorship" overrides any incidental H-1B mention
    if _VISA_NEGATIVE_RE.search(text):
        return "negative"
    if _VISA_POSITIVE_RE.search(text):
        return "positive"
    return "unknown"


def apply_hard_filters(jobs: list[dict], profile: dict) -> list[dict]:
    """
    Filter jobs against user's hard constraints.

    Profile fields used:
        salary_min (float): minimum acceptable salary
        locations (list[str]): acceptable locations e.g. ["remote", "bay area", "nyc"]
        max_experience_years (int): user's years of experience — used to exclude overqualified-req jobs
        min_company_size (int): minimum company headcount (0 = no restriction)
        needs_visa (bool): True if H-1B or OPT sponsorship required
        excluded_industries (list[str]): industries to exclude (e.g. ["defense"])
        exclude_senior (bool): True if user should not see Senior/Staff titles
        exclude_junior (bool): True if user should not see Junior/Entry titles
        require_full_time (bool): True if contract/temp roles should be excluded
    """
    salary_min = float(profile.get("salary_min", 0))
    locations = [loc.lower().strip() for loc in profile.get("locations", [])]
    max_exp = int(profile.get("max_experience_years", 99))
    min_company_size = int(profile.get("min_company_size", 0))
    needs_visa = bool(profile.get("needs_visa", False))
    excluded_industries = [
        ind.lower() for ind in profile.get("excluded_industries", [])
    ]
    exclude_senior = bool(profile.get("exclude_senior", False))
    exclude_junior = bool(profile.get("exclude_junior", False))
    require_full_time = bool(profile.get("require_full_time", False))

    passed, filtered = [], []

    for job in jobs:
        title = str(job.get("title", ""))
        job_location = str(job.get("location", "")).lower()
        is_remote = bool(job.get("remote", False))
        job_salary_min = float(job.get("salary_min", 0) or 0)
        job_exp_required = int(job.get("experience_years", 0) or 0)
        # Kaggle jobs have experience_years=0 in metadata — parse from full description
        if job_exp_required == 0:
            job_exp_required = _parse_experience_years(job.get("description", ""))
        # Fallback: infer from title seniority when description has no explicit number
        if job_exp_required == 0:
            title_lower = title.lower()
            if any(
                kw in title_lower
                for kw in (
                    "staff",
                    "principal",
                    "director",
                    "vp",
                    "vice president",
                    "head of",
                )
            ):
                job_exp_required = 8
            elif any(kw in title_lower for kw in ("senior", "sr.", "sr ")):
                job_exp_required = 5
            elif any(kw in title_lower for kw in ("lead",)):
                job_exp_required = 4
        # Store resolved value back so downstream (scorer, frontend) can use it
        job["experience_years"] = job_exp_required
        company_size = int(job.get("company_size", 0) or 0)
        sponsors_visa = bool(job.get("sponsors_visa", False))
        industry = str(job.get("industry", "")).lower()
        job_type = _normalize_job_type(job.get("job_type", "full-time"))

        reasons = []

        # 1. Salary filter
        if salary_min > 0 and job_salary_min > 0 and job_salary_min < salary_min:
            reasons.append(f"salary ${job_salary_min:,.0f} < min ${salary_min:,.0f}")

        # 2. Location filter
        # blank → skip filter (no preference set)
        # "remote" → only remote jobs
        # "remote" + cities → remote OR matching city
        # "any" / "anywhere" → treated as USA (remote OR US-based)
        # cities only → only matching city jobs
        _wants_any = not locations
        _effective_locations = list(locations)
        if any(loc in {"any", "anywhere"} for loc in locations):
            # "any" means USA: replace with usa sentinel so the US check below fires
            _effective_locations = [
                loc for loc in locations if loc not in {"any", "anywhere"}
            ] + ["usa"]
        if not _wants_any:
            _wants_remote = "remote" in _effective_locations
            _specific_locs = [loc for loc in _effective_locations if loc not in {"remote", "any", "anywhere", ""}]
            loc_lower = job_location.lower()

            us_states = {
                "al","ak","az","ar","ca","co","ct","de","fl","ga","hi","id","il","in",
                "ia","ks","ky","la","me","md","ma","mi","mn","ms","mo","mt","ne","nv",
                "nh","nj","nm","ny","nc","nd","oh","ok","or","pa","ri","sc","sd","tn",
                "tx","ut","vt","va","wa","wv","wi","wy","dc",
            }
            is_us = (
                "united states" in loc_lower
                or "usa" in loc_lower
                or loc_lower.endswith(", us")
                or any(f", {s}" in loc_lower for s in us_states)
            )
            wants_us_only = any(loc in {"usa", "us", "united states"} for loc in _specific_locs)

            if wants_us_only:
                location_ok = is_remote or is_us
            else:
                location_ok = (
                    (_wants_remote and is_remote)
                    or any(loc in loc_lower for loc in _specific_locs)
                )
            if not location_ok:
                reasons.append(f"location '{job_location}' not in {_effective_locations}")

        # 3. Experience required vs user's stated cap (0 = no cap)
        if max_exp > 0 and job_exp_required > max_exp:
            reasons.append(f"requires {job_exp_required}yr exp, cap is {max_exp}yr")

        # 4. Company size
        if (
            min_company_size > 0
            and company_size > 0
            and company_size < min_company_size
        ):
            reasons.append(f"company size {company_size} < min {min_company_size}")

        # 5. Visa sponsorship (tri-state: positive / unknown / negative)
        if needs_visa:
            visa_signal = classify_visa_signal(job.get("description", ""))
            # Explicit metadata trumps description heuristic
            if bool(job.get("sponsors_visa", False)):
                visa_signal = "positive"
            job["visa_signal"] = visa_signal
            if visa_signal == "negative":
                reasons.append("description states no sponsorship")

        # 6. Job-type exclusions (contract / temp / internship / volunteer / unpaid etc.)
        exclude_types = [
            t.lower().strip() for t in profile.get("exclude_job_types", [])
        ]
        # Visa-constrained users implicitly exclude contract/temp/freelance/part-time
        if needs_visa:
            exclude_types = list(
                set(exclude_types) | {"contract", "temporary", "freelance", "part-time"}
            )
        # Backward-compat: honour legacy require_full_time flag
        if require_full_time and not exclude_types:
            exclude_types = list(CONTRACT_JOB_TYPES)
        if exclude_types:
            if any(t in job_type for t in exclude_types):
                reasons.append(f"job type '{job_type}' excluded")
            # Catch unpaid/volunteer/internship even when job_type field says full-time
            title_check = {"unpaid", "volunteer", "internship", "intern"} & set(
                exclude_types
            )
            if title_check and any(kw in title.lower() for kw in title_check):
                reasons.append(f"title indicates excluded type")

        # 7. Industry exclusions (e.g. Aisha: no defense)
        # Check both industry field AND title/description for defense keywords
        if excluded_industries:
            excl_set = set(excl.lower() for excl in excluded_industries)
            industry_match = any(excl in industry for excl in excl_set)
            # Also catch clearance/defense titles even when industry field is empty
            defense_title_keywords = {
                "ts/sci",
                "clearance",
                "secret clearance",
                "top secret",
                "dod",
                "defense",
                "defence",
                "military",
                "government contractor",
            }
            title_match = (
                any(kw in title.lower() for kw in defense_title_keywords)
                if excl_set & {"defense", "defence", "military"}
                else False
            )
            if industry_match or title_match:
                reasons.append(f"excluded industry/title (defense)")

        # 8. Non-English jobs — filter out German/European language postings
        if NON_ENGLISH_PATTERNS.search(title):
            reasons.append(f"non-English job title: '{title}'")

        # 9. Seniority filters
        if exclude_senior and _title_contains(title, SENIOR_KEYWORDS):
            reasons.append(f"senior title excluded: '{title}'")

        if exclude_junior and _title_contains(title, JUNIOR_KEYWORDS):  # filter 10
            reasons.append(f"junior title excluded: '{title}'")

        if reasons:
            filtered.append((job, reasons))
        else:
            passed.append(job)

    logger.info(f"Hard filters: {len(passed)} passed, {len(filtered)} excluded")
    return passed
