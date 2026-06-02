"""
JobPilot — Streamlit UI
6 pages: Profile Setup | Job Matches | Accepted Jobs | My Resumes | Resume Preview | Market Analytics
"""
import io
import json
import os
from datetime import datetime

import httpx
import streamlit as st

API_BASE = os.getenv("API_BASE", "http://localhost:8000/api")

st.set_page_config(
    page_title="JobPilot",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Global CSS ──────────────────────────────────────────────────────────────
st.markdown("""
<style>
html, body, [class*="css"] { font-family: 'Inter', 'Segoe UI', sans-serif; }

[data-testid="stSidebar"] { background-color: #0f172a; }
[data-testid="stSidebar"] * { color: #e2e8f0 !important; }
[data-testid="stSidebar"] hr { border-color: #334155; }

.page-header { padding: 1.5rem 0 0.5rem 0; border-bottom: 2px solid #e2e8f0; margin-bottom: 1.5rem; }
.page-header h1 { font-size: 1.8rem; font-weight: 700; color: #0f172a; margin: 0; }
.page-header p { color: #64748b; margin: 0.3rem 0 0 0; font-size: 0.95rem; }

.job-title { font-size: 1.1rem; font-weight: 700; color: #0f172a; margin: 0 0 0.2rem 0; }
.job-meta { font-size: 0.88rem; color: #475569; margin-bottom: 0.5rem; }

.score-badge { display: inline-block; padding: 2px 10px; border-radius: 20px; font-size: 0.8rem; font-weight: 600; margin-left: 0.4rem; }
.score-high   { background: #dcfce7; color: #166534; }
.score-medium { background: #fef9c3; color: #854d0e; }
.score-low    { background: #fee2e2; color: #991b1b; }

.accepted-badge { display: inline-block; background: #dcfce7; color: #166534; border: 1px solid #86efac; border-radius: 20px; padding: 2px 12px; font-size: 0.82rem; font-weight: 600; }
.accepted-border { border-left: 4px solid #16a34a !important; }

.skill-chip { display: inline-block; background: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe; border-radius: 6px; padding: 2px 9px; font-size: 0.78rem; font-weight: 500; margin: 2px 3px 2px 0; }

.section-label { font-size: 0.75rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.08em; color: #94a3b8; margin-bottom: 0.4rem; }

.metric-card { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 1.1rem 1.4rem; text-align: center; }
.metric-value { font-size: 2rem; font-weight: 700; color: #0f172a; }
.metric-label { font-size: 0.85rem; color: #64748b; margin-top: 0.2rem; }

.info-box { background: #f0f9ff; border-left: 4px solid #38bdf8; border-radius: 0 8px 8px 0; padding: 0.8rem 1rem; font-size: 0.9rem; color: #0369a1; margin-bottom: 1rem; }

.avatar { display: inline-flex; align-items: center; justify-content: center; width: 44px; height: 44px; border-radius: 50%; background: #1d4ed8; color: white; font-weight: 700; font-size: 1rem; margin-right: 12px; flex-shrink: 0; }

.resume-preview-card { background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 2rem 2.5rem; margin-bottom: 1rem; box-shadow: 0 1px 4px rgba(0,0,0,0.06); }
.resume-name { font-size: 1.5rem; font-weight: 700; color: #0f172a; text-align: center; margin-bottom: 0.2rem; }
.resume-contact { font-size: 0.85rem; color: #64748b; text-align: center; margin-bottom: 1rem; }
.resume-section { font-size: 0.9rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: #1d4ed8; border-bottom: 1.5px solid #bfdbfe; margin: 1rem 0 0.5rem 0; padding-bottom: 3px; }
.resume-body { font-size: 0.9rem; color: #1e293b; line-height: 1.6; }
.resume-bullet { font-size: 0.88rem; color: #334155; margin: 2px 0 2px 1.2rem; }

.stButton > button[kind="primary"] { background-color: #1d4ed8; border: none; border-radius: 8px; font-weight: 600; }
.stButton > button[kind="primary"]:hover { background-color: #1e40af; }
.stButton > button { border-radius: 8px; font-weight: 500; }
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input, [data-testid="stTextArea"] textarea { border-radius: 8px; border-color: #e2e8f0; }
hr { border: none; border-top: 1px solid #e2e8f0; margin: 1rem 0; }
#MainMenu, footer { visibility: hidden; }

/* Red asterisk on required field labels */
label[data-testid="stWidgetLabel"] span:last-child { color: #ef4444; }

/* Highlight changed resume content */
.resume-changed { background: #fef9c3; border-left: 3px solid #f59e0b; padding: 2px 6px; border-radius: 3px; }
</style>
""", unsafe_allow_html=True)


# ── Predefined skills list ───────────────────────────────────────────────────
PREDEFINED_SKILLS = [
    "Python", "R", "SQL", "Java", "Scala", "C++", "JavaScript", "TypeScript", "Go",
    "Machine Learning", "Deep Learning", "NLP", "Computer Vision",
    "PyTorch", "TensorFlow", "scikit-learn", "Keras", "XGBoost", "LightGBM",
    "pandas", "NumPy", "Spark", "PySpark", "Kafka", "Airflow", "dbt", "Databricks",
    "PostgreSQL", "MySQL", "MongoDB", "Redis", "BigQuery", "Snowflake",
    "AWS", "GCP", "Azure", "Docker", "Kubernetes", "Terraform", "CI/CD",
    "Tableau", "Power BI", "Looker", "Excel",
    "Statistics", "A/B Testing", "Causal Inference", "Bayesian Methods",
    "Data Engineering", "MLOps", "Feature Engineering", "Model Deployment",
    "Communication", "Leadership", "Project Management", "Agile", "Product Sense",
]


# ── Helpers ──────────────────────────────────────────────────────────────────
def _score_class(score: float) -> str:
    if score >= 0.65:
        return "score-high"
    if score >= 0.45:
        return "score-medium"
    return "score-low"


def _skill_chips(skills: list[str]) -> str:
    return "".join(f'<span class="skill-chip">{s}</span>' for s in skills)


def _avatar(company: str) -> str:
    initials = "".join(w[0] for w in company.split()[:2]).upper() or "?"
    colors_list = ["#1d4ed8", "#7c3aed", "#0f766e", "#b45309", "#be123c"]
    color = colors_list[sum(ord(c) for c in company) % len(colors_list)]
    return f'<span class="avatar" style="background:{color}">{initials}</span>'


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    """Extract plain text from PDF bytes using pdfplumber."""
    import pdfplumber
    text_parts = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            t = page.extract_text()
            if t:
                text_parts.append(t)
    return "\n".join(text_parts)


def _resume_preview_html(resume_data: dict, original_text: str = "") -> str:
    """
    Render resume dict as styled HTML.
    If original_text is provided, bullets/summary not found in original are highlighted yellow
    to show what the AI changed.
    """
    def _is_changed(text: str) -> bool:
        """Return True if this text doesn't appear (roughly) in the original resume."""
        if not original_text or not text:
            return False
        # Check if any 6-word sequence from the new text exists in original
        words = text.split()
        if len(words) < 4:
            return False
        for i in range(len(words) - 3):
            phrase = " ".join(words[i:i+4]).lower()
            if phrase in original_text.lower():
                return False
        return True

    def _wrap(text: str, css_class: str) -> str:
        if _is_changed(text):
            return f'<span class="resume-changed">{text}</span>'
        return text

    name = resume_data.get("contact_header", "").split("|")[0].strip()
    contact = resume_data.get("contact_header", "")
    html = '<div class="resume-preview-card">'
    html += f'<div class="resume-name">{name}</div>'
    html += f'<div class="resume-contact">{contact}</div>'

    if resume_data.get("summary"):
        html += '<div class="resume-section">Professional Summary</div>'
        summary = _wrap(resume_data["summary"], "summary")
        html += f'<div class="resume-body">{summary}</div>'

    if resume_data.get("skills"):
        html += '<div class="resume-section">Skills</div>'
        html += f'<div class="resume-body">{" · ".join(resume_data["skills"])}</div>'

    if resume_data.get("experience"):
        html += '<div class="resume-section">Experience</div>'
        for exp in resume_data["experience"]:
            html += f'<div class="resume-body" style="margin-top:0.5rem"><strong>{exp.get("title","")}</strong> — {exp.get("company","")} <em>({exp.get("dates","")})</em></div>'
            for b in exp.get("bullets", []):
                bullet_html = _wrap(b, "bullet")
                html += f'<div class="resume-bullet">• {bullet_html}</div>'

    if resume_data.get("education"):
        html += '<div class="resume-section">Education</div>'
        html += f'<div class="resume-body">{resume_data["education"]}</div>'

    if original_text:
        html += '<div style="margin-top:1rem;font-size:0.78rem;color:#94a3b8"><span style="background:#fef9c3;padding:1px 6px;border-radius:3px;border-left:3px solid #f59e0b">&nbsp;</span> Highlighted sections were rewritten to match this job</div>'

    html += '</div>'
    return html


def _resume_to_text(resume_data: dict) -> str:
    """Convert resume dict to plain editable text."""
    lines = []
    lines.append(resume_data.get("contact_header", ""))
    lines.append("")
    if resume_data.get("summary"):
        lines.append("PROFESSIONAL SUMMARY")
        lines.append(resume_data["summary"])
        lines.append("")
    if resume_data.get("skills"):
        lines.append("SKILLS")
        lines.append(", ".join(resume_data["skills"]))
        lines.append("")
    if resume_data.get("experience"):
        lines.append("EXPERIENCE")
        for exp in resume_data["experience"]:
            lines.append(f"{exp.get('title','')} — {exp.get('company','')} ({exp.get('dates','')})")
            for b in exp.get("bullets", []):
                lines.append(f"  • {b}")
        lines.append("")
    if resume_data.get("education"):
        lines.append("EDUCATION")
        lines.append(resume_data["education"])
    return "\n".join(lines)


def _generate_resume_api(job: dict) -> tuple[bytes | None, dict | None]:
    """Call /api/generate-resume. Returns (pdf_bytes, resume_data) or (None, None) on error."""
    import base64
    profile = st.session_state.profile
    matched_skills = job.get("matched_skills", [])
    original_text = ""
    if st.session_state.uploaded_pdf_bytes:
        try:
            original_text = _extract_pdf_text(st.session_state.uploaded_pdf_bytes)
        except Exception:
            original_text = ""

    payload = {
        "profile": profile,
        "job": job,
        "matched_skills": matched_skills,
        "original_resume_text": original_text or None,
    }
    try:
        resp = httpx.post(f"{API_BASE}/generate-resume", json=payload, timeout=90)
        if resp.status_code == 200:
            data = resp.json()
            pdf_bytes = base64.b64decode(data["pdf_b64"])
            resume_data = data.get("resume_data", {})
            return pdf_bytes, resume_data
        st.error(f"Resume generation failed: {resp.text}")
    except Exception as e:
        st.error(str(e))
    return None, None


def _send_feedback(job: dict, action: str):
    """Send feedback to API, update weights, refresh job list."""
    try:
        resp = httpx.post(
            f"{API_BASE}/feedback",
            json={"job": job, "profile": st.session_state.profile, "action": action},
            timeout=15,
        )
        if resp.status_code == 200:
            data = resp.json()
            st.session_state.weights = data["updated_weights"]
            st.session_state.feedback_count = data["feedback_count"]
            resp2 = httpx.post(
                f"{API_BASE}/search",
                json={"profile": st.session_state.profile, "top_n": 20},
                timeout=60,
            )
            if resp2.status_code == 200:
                st.session_state.jobs = resp2.json()["jobs"]
            st.rerun()
    except Exception as e:
        st.error(f"Feedback failed: {e}")


# ── Session state defaults ───────────────────────────────────────────────────
defaults = {
    "profile": {},
    "jobs": [],
    "weights": {},
    "feedback_count": 0,
    "selected_skills": [],          # Feature 2: skills multiselect
    "uploaded_pdf_bytes": None,     # Feature 3: raw PDF bytes for resume rewrite
    "accepted_jobs": [],            # Feature 4/6: list of accepted job dicts
    "accepted_job_ids": set(),      # Feature 5: O(1) lookup
    "rejected_job_ids": set(),      # tracks rejected jobs
    "skipped_job_ids": set(),       # tracks skipped jobs
    "resume_job_ids": set(),        # tracks jobs with generated resumes
    "resumes": {},                  # Feature 7: job_id → {pdf_bytes, resume_text, job_title, company, ts}
    "preview_resume_id": None,      # Feature 8: which resume to preview
    "generated_resume": None,       # legacy key kept for compatibility
    "parsed_resume_filename": None, # tracks which PDF has been parsed to prevent rerun loop
    "new_job_ids": set(),           # job_ids added in most recent refresh (for "New" badge)
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🧭 JobPilot")
    st.markdown("<p style='font-size:0.82rem;color:#94a3b8;margin-top:-8px'>Smart Job Matcher & Resume Builder</p>", unsafe_allow_html=True)
    st.markdown("---")

    page = st.radio(
        "Navigation",
        ["Profile Setup", "Job Matches", "Accepted Jobs", "My Resumes", "Resume Preview", "Market Analytics"],
        label_visibility="collapsed",
    )

    st.markdown("---")

    if st.session_state.weights:
        st.markdown("<p style='font-size:0.75rem;font-weight:600;text-transform:uppercase;letter-spacing:0.08em;color:#94a3b8'>Scorer Weights</p>", unsafe_allow_html=True)
        labels = {"w1_embedding": "Semantic Match", "w2_skill": "Skill Overlap",
                  "w3_salary": "Salary Fit", "w4_location": "Location", "w5_industry": "Industry"}
        for k, v in st.session_state.weights.items():
            st.progress(float(v), text=f"{labels.get(k, k)}: {v:.2f}")

    st.markdown("<br>", unsafe_allow_html=True)
    if st.session_state.jobs:
        st.markdown(f"<p style='font-size:0.82rem;color:#94a3b8'>Matches: {len(st.session_state.jobs)}</p>", unsafe_allow_html=True)
    if st.session_state.accepted_jobs:
        st.markdown(f"<p style='font-size:0.82rem;color:#94a3b8'>Accepted: {len(st.session_state.accepted_jobs)}</p>", unsafe_allow_html=True)
    if st.session_state.resumes:
        st.markdown(f"<p style='font-size:0.82rem;color:#94a3b8'>Resumes: {len(st.session_state.resumes)}</p>", unsafe_allow_html=True)
    if st.session_state.feedback_count:
        st.markdown(f"<p style='font-size:0.82rem;color:#94a3b8'>Feedback rounds: {st.session_state.feedback_count}</p>", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
# PAGE 1 — Profile Setup
# ═══════════════════════════════════════════════════════════════════════════
if page == "Profile Setup":
    st.markdown('<div class="page-header"><h1>Your Profile</h1><p>Tell us about yourself. The more detail you provide, the better your matches.</p></div>', unsafe_allow_html=True)

    # Resume upload
    col_up, col_tip = st.columns([1, 1])
    with col_up:
        st.markdown('<p class="section-label">Resume Upload</p>', unsafe_allow_html=True)
        uploaded = st.file_uploader(
            "Upload your resume to auto-fill the form below",
            type=["pdf"],
            label_visibility="collapsed",
        )
        st.caption("📄 PDF only · Digitally created (not scanned) · Multi-page supported · Export Word/Google Docs as PDF first")
        if uploaded:
            # Only parse once per file — track by filename to prevent infinite rerun loop
            if uploaded.name != st.session_state.get("parsed_resume_filename"):
                st.session_state.uploaded_pdf_bytes = uploaded.getvalue()
                with st.spinner("Parsing your resume..."):
                    try:
                        resp = httpx.post(
                            f"{API_BASE.replace('/api', '')}/parse-resume",
                            files={"file": (uploaded.name, uploaded.getvalue(), "application/pdf")},
                            timeout=30,
                        )
                        if resp.status_code == 200:
                            parsed = resp.json()
                            st.session_state.profile.update(parsed)
                            # Sync parsed skills into selected_skills for the multiselect
                            existing = set(s.lower() for s in st.session_state.selected_skills)
                            for skill in parsed.get("skills", []):
                                if skill.lower() not in existing:
                                    st.session_state.selected_skills.append(skill)
                            st.session_state.parsed_resume_filename = uploaded.name
                            st.success("Resume parsed! Fields pre-filled below.")
                            st.rerun()
                    except Exception as e:
                        st.warning(f"Could not auto-parse resume: {e}")

    with col_tip:
        st.markdown('<div class="info-box"><strong>How it works</strong><br>Upload your PDF and we extract your skills, experience, and target roles automatically. You can review and edit every field before searching.</div>', unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("<p style='font-size:0.85rem;color:#64748b'>Fields marked <span style='color:#ef4444;font-weight:700'>*</span> are required before searching.</p>", unsafe_allow_html=True)
    p = st.session_state.profile

    # About You
    st.markdown('<p class="section-label">About You</p>', unsafe_allow_html=True)
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("Full Name <span style='color:#ef4444'>\\*</span>", unsafe_allow_html=True)
        name = st.text_input("Full Name", value=p.get("name", ""), placeholder="e.g. Jane Smith", label_visibility="collapsed")
        current_title = st.text_input("Current Title", value=p.get("current_title", ""), placeholder="e.g. Data Analyst")
        years_exp = st.number_input("Years of Experience", min_value=0, max_value=40, value=int(p.get("years_experience", 0)), step=1)
        education = st.text_input("Education", value=p.get("education", ""), placeholder="e.g. MSBA, UC Davis, 2026")
        st.markdown("Target Roles <span style='color:#ef4444'>\\*</span> (comma-separated)", unsafe_allow_html=True)
        target_roles = st.text_input("Target Roles", value=", ".join(p.get("target_roles", [])), placeholder="ML Engineer, Data Scientist...", label_visibility="collapsed")

    with col2:
        # Feature 2: Skills multiselect + custom add
        st.markdown("<p class='section-label' style='margin-bottom:4px'>Skills <span style='color:#ef4444'>*</span></p>", unsafe_allow_html=True)

        selected = st.multiselect(
            "Select from common skills",
            options=PREDEFINED_SKILLS,
            default=[s for s in st.session_state.selected_skills if s in PREDEFINED_SKILLS],
            label_visibility="collapsed",
        )
        # Merge multiselect with any custom skills not in predefined list
        custom_skills = [s for s in st.session_state.selected_skills if s not in PREDEFINED_SKILLS]
        st.session_state.selected_skills = selected + custom_skills

        # Custom skill add
        col_custom, col_add = st.columns([3, 1])
        with col_custom:
            custom_input = st.text_input("Add a custom skill", placeholder="e.g. LangChain", label_visibility="collapsed", key="custom_skill_input")
        with col_add:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("Add", key="add_custom_skill"):
                val = custom_input.strip()
                if val and val not in st.session_state.selected_skills:
                    st.session_state.selected_skills.append(val)
                    st.rerun()

        # Chip display
        if st.session_state.selected_skills:
            st.markdown(_skill_chips(st.session_state.selected_skills), unsafe_allow_html=True)
        else:
            st.caption("No skills selected yet.")

    st.markdown("---")

    # Job Preferences
    st.markdown('<p class="section-label">Job Preferences</p>', unsafe_allow_html=True)
    col3, col4 = st.columns(2)
    with col3:
        salary_min = st.number_input("Minimum Salary (USD)", min_value=0, max_value=500000, value=int(p.get("salary_min", 80000)), step=5000)
        st.markdown("Preferred Locations <span style='color:#ef4444'>\\*</span> (comma-separated)", unsafe_allow_html=True)
        locations_raw = st.text_input("Preferred Locations", value=", ".join(p.get("locations", [])), placeholder="Remote, Bay Area, New York...", label_visibility="collapsed")
        preferred_industries = st.text_input("Preferred Industries", value=", ".join(p.get("preferred_industries", [])), placeholder="tech, healthcare, finance...")
    with col4:
        excluded_industries = st.text_input("Excluded Industries", value=", ".join(p.get("excluded_industries", [])), placeholder="defense, military...")
        min_company_size = st.number_input("Min Company Size (employees, 0 = any)", min_value=0, value=int(p.get("min_company_size", 0)), step=10)

    st.markdown("---")

    # Filters
    st.markdown('<p class="section-label">Filters</p>', unsafe_allow_html=True)
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        needs_visa = st.checkbox("Needs Visa Sponsorship", value=p.get("needs_visa", False))
    with col_b:
        exclude_senior = st.checkbox("Exclude Senior / Staff titles", value=p.get("exclude_senior", False))
    with col_c:
        exclude_junior = st.checkbox("Exclude Junior / Entry titles", value=p.get("exclude_junior", False))

    st.markdown("<br>", unsafe_allow_html=True)

    if st.button("Find My Best Matches →", type="primary"):
        # Mandatory field validation
        missing = []
        if not name.strip():
            missing.append("Full Name")
        if not st.session_state.selected_skills:
            missing.append("Skills (at least one)")
        if not target_roles.strip():
            missing.append("Target Roles")
        if not locations_raw.strip():
            missing.append("Preferred Locations")
        if missing:
            st.error(f"Please fill in the following required fields before searching: **{', '.join(missing)}**")
            st.stop()

        locations = [loc.strip() for loc in locations_raw.split(",") if loc.strip()]
        pref_ind = [i.strip() for i in preferred_industries.split(",") if i.strip()]
        excl_ind = [i.strip() for i in excluded_industries.split(",") if i.strip()]
        roles = [r.strip() for r in target_roles.split(",") if r.strip()]

        st.session_state.profile = {
            "name": name,
            "current_title": current_title,
            "skills": st.session_state.selected_skills,
            "years_experience": int(years_exp),
            "education": education,
            "target_roles": roles,
            "salary_min": float(salary_min),
            "locations": locations,
            "preferred_industries": pref_ind,
            "excluded_industries": excl_ind,
            "min_company_size": int(min_company_size),
            "needs_visa": needs_visa,
            "exclude_senior": exclude_senior,
            "exclude_junior": exclude_junior,
            "require_full_time": needs_visa,
            "max_experience_years": int(years_exp) + 2,
        }

        with st.spinner("Finding your best matches..."):
            try:
                resp = httpx.post(f"{API_BASE}/search", json={"profile": st.session_state.profile, "top_n": 20}, timeout=60)
                if resp.status_code == 200:
                    data = resp.json()
                    st.session_state.jobs = data["jobs"]
                    st.session_state.weights = data["weights_used"]
                    total = data.get("total_candidates", 0)
                    found = len(st.session_state.jobs)
                    if found == 0:
                        st.warning(f"No matches found after filters ({total} candidates retrieved). Try relaxing salary, location, or experience filters.")
                    else:
                        st.success(f"Found **{found} matches** from {total} candidates. Head to **Job Matches** to review them.")
                else:
                    st.error(f"Search failed: {resp.text}")
            except Exception as e:
                st.error(f"Could not reach API: {e}")


# ═══════════════════════════════════════════════════════════════════════════
# PAGE 2 — Job Matches
# ═══════════════════════════════════════════════════════════════════════════
elif page == "Job Matches":
    st.markdown('<div class="page-header"><h1>Your Top Matches</h1><p>Ranked by semantic fit, skill overlap, salary, and location. Accept, reject, or skip to teach the system your preferences.</p></div>', unsafe_allow_html=True)

    col_refresh, col_download, _ = st.columns([1.2, 1.2, 5])
    with col_refresh:
        if st.button("🔄 Refresh Jobs"):
            with st.spinner("Fetching latest postings..."):
                try:
                    resp = httpx.post(f"{API_BASE}/refresh", timeout=60)
                    if resp.status_code == 200:
                        new_count = resp.json().get("new_jobs", 0)
                        if new_count > 0 and st.session_state.profile:
                            # Re-run search so results include newly ingested jobs
                            old_ids = {j["job_id"] for j in st.session_state.jobs}
                            sresp = httpx.post(
                                f"{API_BASE}/search",
                                json={"profile": st.session_state.profile, "top_n": 20},
                                timeout=60,
                            )
                            if sresp.status_code == 200:
                                sdata = sresp.json()
                                st.session_state.jobs = sdata["jobs"]
                                st.session_state.weights = sdata["weights_used"]
                                new_ids = {j["job_id"] for j in st.session_state.jobs} - old_ids
                                st.session_state.new_job_ids = new_ids
                                st.success(f"Added {new_count} new jobs · results updated ({len(new_ids)} new in your matches).")
                            else:
                                st.success(f"Added {new_count} new jobs. Click 'Find My Best Matches' to re-rank.")
                        elif new_count == 0:
                            st.info("No new jobs found from the API right now.")
                        else:
                            st.success(f"Added {new_count} new jobs. Fill in your profile and search to see them.")
                        st.rerun()
                    else:
                        st.error("Refresh failed.")
                except Exception as e:
                    st.error(str(e))

    with col_download:
        if st.session_state.jobs:
            job_ids = ",".join(j["job_id"] for j in st.session_state.jobs)
            try:
                resp = httpx.get(f"{API_BASE}/download-jobs", params={"job_ids": job_ids}, timeout=30)
                if resp.status_code == 200:
                    st.download_button("⬇️ Export CSV", data=resp.content, file_name="jobpilot_matches.csv", mime="text/csv")
            except Exception:
                pass

    if not st.session_state.jobs:
        st.markdown('<div class="info-box" style="margin-top:2rem">No matches loaded yet. Go to <strong>Profile Setup</strong> and click <strong>Find My Best Matches</strong>.</div>', unsafe_allow_html=True)
    else:
        st.markdown(f"<p style='color:#64748b;font-size:0.9rem;margin-bottom:1rem'>Showing <strong>{len(st.session_state.jobs)}</strong> matches · Feedback re-ranks results in real time</p>", unsafe_allow_html=True)

        for i, job in enumerate(st.session_state.jobs):
            job_id = job["job_id"]
            is_accepted = job_id in st.session_state.accepted_job_ids
            is_rejected = job_id in st.session_state.rejected_job_ids
            is_skipped  = job_id in st.session_state.skipped_job_ids
            has_resume  = job_id in st.session_state.resume_job_ids
            is_actioned = is_accepted or is_rejected or is_skipped

            score_pct = int(job["score"] * 100)
            sc = _score_class(job["score"])
            salary_str = (
                f"${job['salary_min']:,.0f} – ${job['salary_max']:,.0f}" if job.get("salary_max")
                else (f"${job['salary_min']:,.0f}+" if job.get("salary_min") else "Salary not listed")
            )
            remote_badge = "🌐 Remote" if job.get("remote") else f"📍 {job.get('location', 'Location not listed')}"

            # Card left-border color based on action taken
            if is_accepted:
                border_style = "border-left: 4px solid #16a34a; padding-left: 12px;"
            elif is_rejected:
                border_style = "border-left: 4px solid #dc2626; padding-left: 12px;"
            elif is_skipped:
                border_style = "border-left: 4px solid #94a3b8; padding-left: 12px;"
            else:
                border_style = ""
            st.markdown(f'<div style="{border_style}">', unsafe_allow_html=True)

            col_info, col_actions = st.columns([4, 1])
            with col_info:
                if is_accepted:
                    status_html = '<span class="accepted-badge">✓ Accepted</span>'
                elif is_rejected:
                    status_html = '<span style="display:inline-block;background:#fee2e2;color:#991b1b;border:1px solid #fca5a5;border-radius:20px;padding:2px 12px;font-size:0.82rem;font-weight:600">✗ Rejected</span>'
                elif is_skipped:
                    status_html = '<span style="display:inline-block;background:#f1f5f9;color:#64748b;border:1px solid #cbd5e1;border-radius:20px;padding:2px 12px;font-size:0.82rem;font-weight:600">⏭ Skipped</span>'
                else:
                    status_html = ""

                is_new = job_id in st.session_state.new_job_ids
                new_badge = '<span style="display:inline-block;background:#dcfce7;color:#15803d;border:1px solid #86efac;border-radius:20px;padding:2px 9px;font-size:0.78rem;font-weight:600;margin-left:4px">🆕 New</span>' if is_new else ""
                st.markdown(f"""
                <div style="margin-bottom:0.3rem">
                    <span class="job-title">{job['title']}</span>
                    <span class="score-badge {sc}">{score_pct}% match</span>
                    {new_badge}
                    {status_html}
                </div>
                <div class="job-meta">
                    <span>🏢 {job['company']}</span> &nbsp;
                    <span>{remote_badge}</span> &nbsp;
                    <span>💰 {salary_str}</span>
                </div>
                """, unsafe_allow_html=True)

                if job.get("matched_skills"):
                    st.markdown(_skill_chips(job["matched_skills"][:8]), unsafe_allow_html=True)

                with st.expander("Why ranked here?"):
                    st.write(job.get("explanation", "No explanation available."))
                    if job.get("flag"):
                        st.warning(job["flag"])

                if job.get("url"):
                    st.markdown(f"[View Job Posting ↗]({job['url']})")

            with col_actions:
                st.markdown("<div style='height:0.4rem'></div>", unsafe_allow_html=True)

                if is_actioned:
                    # Show locked action label — no buttons
                    if is_accepted:
                        st.markdown("<p style='color:#16a34a;font-size:0.82rem;font-weight:600;text-align:center;margin:0'>✓ Accepted</p>", unsafe_allow_html=True)
                    elif is_rejected:
                        st.markdown("<p style='color:#dc2626;font-size:0.82rem;font-weight:600;text-align:center;margin:0'>✗ Rejected</p>", unsafe_allow_html=True)
                    elif is_skipped:
                        st.markdown("<p style='color:#94a3b8;font-size:0.82rem;font-weight:600;text-align:center;margin:0'>⏭ Skipped</p>", unsafe_allow_html=True)
                else:
                    if st.button("✅ Accept", key=f"accept_{i}", use_container_width=True):
                        st.session_state.accepted_job_ids.add(job_id)
                        if not any(j["job_id"] == job_id for j in st.session_state.accepted_jobs):
                            job_copy = dict(job)
                            job_copy["accepted_at"] = datetime.now().strftime("%b %d, %Y %H:%M")
                            st.session_state.accepted_jobs.append(job_copy)
                        _send_feedback(job, "accept")

                    if st.button("❌ Reject", key=f"reject_{i}", use_container_width=True):
                        st.session_state.rejected_job_ids.add(job_id)
                        _send_feedback(job, "reject")

                    if st.button("⏭ Skip", key=f"skip_{i}", use_container_width=True):
                        st.session_state.skipped_job_ids.add(job_id)
                        _send_feedback(job, "skip")

                # Resume button — always visible, label changes based on state
                resume_label = "🔄 Regenerate" if has_resume else "📄 Resume"
                if st.button(resume_label, key=f"resume_{i}", type="primary", use_container_width=True):
                    with st.spinner("Generating tailored resume..."):
                        pdf_bytes, resume_data = _generate_resume_api(job)
                        if pdf_bytes:
                            st.session_state.resumes[job_id] = {
                                "pdf_bytes": pdf_bytes,
                                "resume_text": resume_data or {},
                                "job_title": job["title"],
                                "company": job["company"],
                                "timestamp": datetime.now().strftime("%b %d, %Y %H:%M"),
                            }
                            st.session_state.resume_job_ids.add(job_id)
                            st.session_state.preview_resume_id = job_id
                            st.success("Done! Go to My Resumes.")
                            st.rerun()

            st.markdown('</div>', unsafe_allow_html=True)
            st.markdown("<hr>", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
# PAGE 3 — Accepted Jobs
# ═══════════════════════════════════════════════════════════════════════════
elif page == "Accepted Jobs":
    st.markdown('<div class="page-header"><h1>Accepted Jobs</h1><p>Roles you\'ve accepted. Generate a tailored resume for any of them.</p></div>', unsafe_allow_html=True)

    if not st.session_state.accepted_jobs:
        st.markdown('<div class="info-box">No accepted jobs yet. Go to <strong>Job Matches</strong> and click <strong>✅ Accept</strong> on roles you like.</div>', unsafe_allow_html=True)
    else:
        for job in st.session_state.accepted_jobs:
            job_id = job["job_id"]
            score_pct = int(job.get("score", 0) * 100)
            sc = _score_class(job.get("score", 0))
            salary_str = (
                f"${job['salary_min']:,.0f} – ${job['salary_max']:,.0f}" if job.get("salary_max")
                else (f"${job['salary_min']:,.0f}+" if job.get("salary_min") else "Salary not listed")
            )

            col_av, col_info = st.columns([0.08, 0.92])
            with col_av:
                st.markdown(_avatar(job.get("company", "?")), unsafe_allow_html=True)
            with col_info:
                st.markdown(f"""
                <div style="margin-bottom:0.2rem">
                    <span class="job-title">{job['title']}</span>
                    <span class="score-badge {sc}">{score_pct}% match</span>
                </div>
                <div class="job-meta">
                    🏢 {job['company']} &nbsp; 💰 {salary_str} &nbsp; 🕐 Accepted {job.get('accepted_at', '')}
                </div>
                """, unsafe_allow_html=True)

            with st.expander("View Job Description"):
                st.write(job.get("description", job.get("explanation", "No description available.")))

            col_btn, _ = st.columns([1, 4])
            with col_btn:
                already_generated = job_id in st.session_state.resumes
                btn_label = "🔄 Regenerate Resume" if already_generated else "📄 Generate Resume"
                if st.button(btn_label, key=f"gen_accepted_{job_id}", type="primary"):
                    with st.spinner("Generating tailored resume..."):
                        pdf_bytes, resume_data = _generate_resume_api(job)
                        if pdf_bytes:
                            st.session_state.resumes[job_id] = {
                                "pdf_bytes": pdf_bytes,
                                "resume_text": {},
                                "job_title": job["title"],
                                "company": job["company"],
                                "timestamp": datetime.now().strftime("%b %d, %Y %H:%M"),
                            }
                            st.session_state.preview_resume_id = job_id
                            st.success("Resume ready! Go to **My Resumes** to preview and download.")

            st.markdown("<hr>", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
# PAGE 4 — My Resumes
# ═══════════════════════════════════════════════════════════════════════════
elif page == "My Resumes":
    st.markdown('<div class="page-header"><h1>My Resumes</h1><p>All your generated resumes in one place. Preview, edit, or download.</p></div>', unsafe_allow_html=True)

    if not st.session_state.resumes:
        st.markdown('<div class="info-box">No resumes generated yet. Accept a job, then click <strong>📄 Generate Resume</strong>.</div>', unsafe_allow_html=True)
    else:
        for job_id, resume in st.session_state.resumes.items():
            col_info, col_actions = st.columns([3, 1])
            with col_info:
                st.markdown(f"""
                <div style="margin-bottom:0.2rem">
                    <span class="job-title">{resume['job_title']}</span>
                </div>
                <div class="job-meta">
                    🏢 {resume['company']} &nbsp; 🕐 Generated {resume['timestamp']}
                </div>
                """, unsafe_allow_html=True)

            with col_actions:
                if st.button("👁 Preview", key=f"preview_{job_id}", use_container_width=True):
                    st.session_state.preview_resume_id = job_id
                    st.info("Go to **Resume Preview** to view.")

                st.download_button(
                    "⬇️ Download PDF",
                    data=resume["pdf_bytes"],
                    file_name=f"resume_{resume['job_title'].replace(' ', '_')[:30]}_{resume['company'][:20]}.pdf",
                    mime="application/pdf",
                    key=f"dl_{job_id}",
                    use_container_width=True,
                )

                # Regenerate for accepted jobs
                accepted_job = next((j for j in st.session_state.accepted_jobs if j["job_id"] == job_id), None)
                if accepted_job and st.button("🔄 Regenerate", key=f"regen_{job_id}", use_container_width=True):
                    with st.spinner("Regenerating..."):
                        pdf_bytes, resume_data = _generate_resume_api(accepted_job)
                        if pdf_bytes:
                            st.session_state.resumes[job_id]["pdf_bytes"] = pdf_bytes
                            st.session_state.resumes[job_id]["resume_text"] = resume_data or {}
                            st.session_state.resumes[job_id]["timestamp"] = datetime.now().strftime("%b %d, %Y %H:%M")
                            st.success("Regenerated!")
                            st.rerun()

            st.markdown("<hr>", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
# PAGE 5 — Resume Preview
# ═══════════════════════════════════════════════════════════════════════════
elif page == "Resume Preview":
    st.markdown('<div class="page-header"><h1>Resume Preview</h1><p>Review your tailored resume before downloading. Edit the text if needed.</p></div>', unsafe_allow_html=True)

    if not st.session_state.resumes:
        st.markdown('<div class="info-box">No resumes generated yet. Go to <strong>Accepted Jobs</strong> or <strong>Job Matches</strong> and generate a resume.</div>', unsafe_allow_html=True)
    else:
        # Determine which resume to show
        preview_id = st.session_state.preview_resume_id
        resume_ids = list(st.session_state.resumes.keys())

        # Selector if multiple resumes
        if len(resume_ids) > 1:
            options = {rid: f"{st.session_state.resumes[rid]['job_title']} @ {st.session_state.resumes[rid]['company']}" for rid in resume_ids}
            selected_id = st.selectbox(
                "Select resume to preview",
                options=list(options.keys()),
                format_func=lambda x: options[x],
                index=resume_ids.index(preview_id) if preview_id in resume_ids else 0,
            )
        else:
            selected_id = resume_ids[0]

        resume = st.session_state.resumes[selected_id]

        # Header row
        col_title, col_dl = st.columns([3, 1])
        with col_title:
            st.markdown(f"**{resume['job_title']}** at **{resume['company']}** · Generated {resume['timestamp']}")
        with col_dl:
            st.download_button(
                "⬇️ Download PDF",
                data=resume["pdf_bytes"],
                file_name=f"resume_{resume['job_title'].replace(' ','_')[:30]}.pdf",
                mime="application/pdf",
                type="primary",
                use_container_width=True,
            )

        st.markdown("<br>", unsafe_allow_html=True)

        # Feature 8: styled preview if resume_text dict available; otherwise show download note
        resume_data = resume.get("resume_text")
        if resume_data and isinstance(resume_data, dict) and resume_data.get("contact_header"):
            col_preview, col_edit = st.columns([1, 1])
            with col_preview:
                st.markdown('<p class="section-label">Preview</p>', unsafe_allow_html=True)
                original_text = ""
                if st.session_state.uploaded_pdf_bytes:
                    try:
                        original_text = _extract_pdf_text(st.session_state.uploaded_pdf_bytes)
                    except Exception:
                        pass
                st.markdown(_resume_preview_html(resume_data, original_text), unsafe_allow_html=True)
            with col_edit:
                st.markdown('<p class="section-label">Edit Before Downloading</p>', unsafe_allow_html=True)
                plain_text = _resume_to_text(resume_data)
                edited = st.text_area(
                    "Edit resume text",
                    value=plain_text,
                    height=600,
                    label_visibility="collapsed",
                )
                st.caption("Edits shown here are for your review only — the PDF download reflects the AI-generated version.")
        else:
            st.markdown('<div class="info-box">Resume PDF generated. Download it above to view the full formatted version.<br><br>💡 <em>To see the in-app preview, resumes generated via Accepted Jobs will show a styled preview here in a future update.</em></div>', unsafe_allow_html=True)

        st.caption("Review this resume carefully before sending. AI-generated content should be verified for accuracy.")


# ═══════════════════════════════════════════════════════════════════════════
# PAGE 6 — Market Analytics
# ═══════════════════════════════════════════════════════════════════════════
elif page == "Market Analytics":
    st.markdown('<div class="page-header"><h1>Market Analytics</h1><p>Aggregate insights from 42,000+ indexed job postings.</p></div>', unsafe_allow_html=True)

    try:
        resp = httpx.get(f"{API_BASE}/analytics", timeout=15)
        if resp.status_code != 200:
            st.error("Could not load analytics.")
            st.stop()
        data = resp.json()
    except Exception as e:
        st.error(f"Could not reach API: {e}")
        st.stop()

    remote = data["remote_vs_onsite"].get("remote", 0)
    onsite = data["remote_vs_onsite"].get("onsite", 0)
    remote_pct = int(remote / max(data["total_jobs"], 1) * 100)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(f'<div class="metric-card"><div class="metric-value">{data["total_jobs"]:,}</div><div class="metric-label">Total Jobs Indexed</div></div>', unsafe_allow_html=True)
    with col2:
        st.markdown(f'<div class="metric-card"><div class="metric-value">{remote:,}</div><div class="metric-label">Remote Positions ({remote_pct}%)</div></div>', unsafe_allow_html=True)
    with col3:
        st.markdown(f'<div class="metric-card"><div class="metric-value">{onsite:,}</div><div class="metric-label">On-site Positions</div></div>', unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    col_skills, col_salary = st.columns(2)
    with col_skills:
        st.markdown('<p class="section-label">Top In-Demand Skills</p>', unsafe_allow_html=True)
        if data.get("top_skills"):
            import pandas as pd
            st.bar_chart(pd.DataFrame(data["top_skills"]).set_index("skill")["count"], height=320)

    with col_salary:
        st.markdown('<p class="section-label">Salary Distribution</p>', unsafe_allow_html=True)
        if data.get("salary_distribution"):
            import pandas as pd
            st.bar_chart(pd.DataFrame(data["salary_distribution"]).set_index("range")["count"], height=320)

    st.markdown("---")
    st.markdown('<p class="section-label">Jobs by Location (Top 15)</p>', unsafe_allow_html=True)
    if data.get("jobs_by_location"):
        import pandas as pd
        st.bar_chart(pd.DataFrame(data["jobs_by_location"]).set_index("location")["count"], height=280)
