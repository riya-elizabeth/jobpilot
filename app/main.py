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

# UI REDESIGN — Global CSS
st.markdown("""
<style>
/* ── Base ── */
html, body, [class*="css"] {
    font-family: -apple-system, BlinkMacSystemFont, 'Inter', 'Segoe UI', sans-serif;
}
[data-testid="stAppViewContainer"] > .main {
    background-color: #eef0f4;
}
[data-testid="stAppViewContainer"] {
    background-color: #eef0f4;
}
section[data-testid="stMain"] {
    background-color: #eef0f4;
}
#MainMenu, footer, header { visibility: hidden; }

/* ── Sidebar ── */
[data-testid="stSidebar"] { background-color: #0b0d12 !important; }
[data-testid="stSidebar"] * { color: #c8cdd8 !important; }
[data-testid="stSidebar"] hr { border-color: #1e2333; }
[data-testid="stSidebar"] .stRadio label {
    padding: 7px 12px !important;
    border-radius: 6px !important;
    margin-bottom: 2px !important;
    font-size: 0.88rem !important;
    transition: background 0.15s;
}
[data-testid="stSidebar"] .stRadio label:hover {
    background: #13161f !important;
}

/* ── Cards ── */
.jp-card {
    background: #ffffff;
    border: 0.5px solid #eaecf0;
    border-radius: 9px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.05);
    padding: 1.1rem 1.3rem;
    margin-bottom: 0.8rem;
}
.jp-card-accepted {
    background: #fafff6;
    border: 0.5px solid #eaecf0;
    border-left: 3px solid #639922;
    border-radius: 9px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.05);
    padding: 1.1rem 1.3rem;
    margin-bottom: 0.8rem;
}
.jp-card-rejected {
    background: #fff8f8;
    border: 0.5px solid #eaecf0;
    border-left: 3px solid #dc2626;
    border-radius: 9px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.05);
    padding: 1.1rem 1.3rem;
    margin-bottom: 0.8rem;
}

.jp-section-card {
    background: #ffffff;
    border: 0.5px solid #eaecf0;
    border-radius: 9px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.04);
    padding: 1.2rem 1.4rem;
    margin-bottom: 1rem;
}
.jp-upload-zone {
    background: #ffffff;
    border: 1.5px dashed #c8d0e0;
    border-radius: 9px;
    padding: 1.4rem 1.4rem 1rem 1.4rem;
    margin-bottom: 1rem;
}

/* ── Page header ── */
.page-header {
    padding: 0.8rem 0 0.6rem 0;
    border-bottom: 1px solid #dde0e6;
    margin-bottom: 1.4rem;
}
.page-header h1 { font-size: 1.55rem; font-weight: 700; color: #0f172a; margin: 0; }
.page-header p  { color: #64748b; margin: 0.25rem 0 0 0; font-size: 0.88rem; }

/* ── Topbar ── */
.jp-topbar {
    background: #ffffff;
    border-bottom: 0.5px solid #e2e4e9;
    box-shadow: 0 1px 3px rgba(0,0,0,0.04);
    padding: 8px 16px;
    margin-bottom: 1.2rem;
    border-radius: 9px;
    display: flex;
    align-items: center;
    justify-content: space-between;
}
.jp-topbar-left { font-size: 0.82rem; color: #64748b; }
.jp-topbar-left strong { color: #0f172a; font-size: 0.9rem; }
.jp-topbar-badge {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 20px;
    font-size: 0.78rem;
    font-weight: 500;
    background: #f1f5f9;
    color: #475569;
    margin-left: 8px;
}
.jp-topbar-badge-green {
    background: #dcfce7; color: #166534;
}

/* ── Typography ── */
.job-title { font-size: 1.05rem; font-weight: 700; color: #0f172a; margin: 0 0 0.15rem 0; }
.job-meta  { font-size: 0.85rem; color: #475569; margin-bottom: 0.4rem; }
.section-label {
    font-size: 0.72rem; font-weight: 600;
    text-transform: uppercase; letter-spacing: 0.08em;
    color: #94a3b8; margin-bottom: 0.5rem;
}

/* ── Score badges ── */
.score-badge { display: inline-block; padding: 3px 11px; border-radius: 20px; font-size: 0.8rem; font-weight: 600; margin-left: 0.4rem; }
.score-high   { background: #eaf3de; color: #3b6d11; }
.score-medium { background: #e8f3ff; color: #185FA5; }
.score-low    { background: #f1f5f9; color: #475569; }

/* ── Status badges ── */
.accepted-badge { display: inline-block; background: #dcfce7; color: #166534; border: 1px solid #86efac; border-radius: 20px; padding: 2px 12px; font-size: 0.82rem; font-weight: 600; }

/* ── Skill chips ── */
.skill-chip { display: inline-block; background: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe; border-radius: 6px; padding: 2px 9px; font-size: 0.78rem; font-weight: 500; margin: 2px 3px 2px 0; }

/* ── Metric cards ── */
.metric-card  { background: #ffffff; border: 0.5px solid #eaecf0; border-radius: 9px; padding: 1.1rem 1.4rem; text-align: center; box-shadow: 0 1px 4px rgba(0,0,0,0.04); }
.metric-value { font-size: 1.9rem; font-weight: 700; color: #0f172a; }
.metric-label { font-size: 0.83rem; color: #64748b; margin-top: 0.2rem; }

/* ── Info box ── */
.info-box { background: #f0f9ff; border-left: 3px solid #38bdf8; border-radius: 0 8px 8px 0; padding: 0.8rem 1rem; font-size: 0.88rem; color: #0369a1; margin-bottom: 1rem; }

/* ── Avatar ── */
.avatar { display: inline-flex; align-items: center; justify-content: center; width: 40px; height: 40px; border-radius: 50%; background: #e8f3ff; color: #185FA5; font-weight: 700; font-size: 0.9rem; margin-right: 10px; flex-shrink: 0; border: 1px solid #c7dff7; }

/* ── Resume preview (A4 paper style) ── */
.jp-a4-wrapper { background: #d8dce4; padding: 2rem; border-radius: 9px; }
.resume-preview-card {
    background: #fff;
    max-width: 680px;
    margin: 0 auto;
    padding: 2.2rem 2.6rem;
    box-shadow: 0 4px 20px rgba(0,0,0,0.12);
    border-radius: 3px;
}
.resume-name    { font-size: 1.45rem; font-weight: 700; color: #0f172a; text-align: center; margin-bottom: 0.15rem; }
.resume-contact { font-size: 0.82rem; color: #64748b; text-align: center; margin-bottom: 1rem; }
.resume-section {
    font-size: 0.78rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.07em; color: #0f172a;
    border-bottom: 1px solid #e0e2e6;
    margin: 1rem 0 0.45rem 0; padding-bottom: 3px;
}
.resume-body   { font-size: 0.88rem; color: #1e293b; line-height: 1.6; }
.resume-bullet { font-size: 0.85rem; color: #334155; margin: 3px 0 3px 1.1rem; }

/* ── Buttons ── */
.stButton > button[kind="primary"] {
    background-color: #378ADD; border: none; border-radius: 7px; font-weight: 600;
}
.stButton > button[kind="primary"]:hover { background-color: #2d72c4; }
.stButton > button { border-radius: 7px; font-weight: 500; font-size: 0.85rem; }

/* ── Inputs ── */
[data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input,
[data-testid="stTextArea"] textarea {
    border-radius: 7px; border-color: #e2e8f0; background: #fff;
}
hr { border: none; border-top: 0.5px solid #dde0e6; margin: 0.8rem 0; }

/* ── Red asterisk on required fields (only custom-injected spans, not native labels) ── */

/* ── Highlight changed resume content ── */
.resume-changed { background: #fef9c3; border-left: 3px solid #f59e0b; padding: 2px 6px; border-radius: 3px; }

/* ── Divider row ── */
.jp-divider { border: none; border-top: 0.5px solid #eaecf0; margin: 0.6rem 0; }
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
    if score >= 0.85:
        return "score-high"    # green
    if score >= 0.70:
        return "score-medium"  # blue
    return "score-low"         # grey


# UI REDESIGN — topbar helper
def _topbar(page_name: str, subtitle: str, right_html: str = "") -> None:
    st.markdown(f"""
    <div class="jp-topbar">
        <div class="jp-topbar-left">
            <strong>{page_name}</strong>
            <span style="color:#94a3b8;margin:0 5px">/</span>
            <span>{subtitle}</span>
        </div>
        <div>{right_html}</div>
    </div>
    """, unsafe_allow_html=True)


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


def _resume_preview_html(resume_data: dict, changes: dict = {}) -> str:
    """
    Render resume dict as styled HTML.
    If changes dict is provided (from backend _compute_changes), rewritten
    summary and bullets are highlighted yellow.
    changes = { "summary": bool, "experience": [[bool, ...], ...] }
    """
    summary_changed = bool(changes.get("summary", False))
    exp_changes = changes.get("experience", [])  # list[list[bool]]

    def _wrap_if(text: str, flag: bool) -> str:
        if flag:
            return f'<span class="resume-changed">{text}</span>'
        return text

    header = resume_data.get("contact_header", "")
    parts = [p.strip() for p in header.split("|")]
    name = parts[0] if parts else ""
    contact_rest = " · ".join(parts[1:]) if len(parts) > 1 else ""

    html = '<div class="resume-preview-card">'
    html += f'<div class="resume-name">{name}</div>'
    if contact_rest:
        html += f'<div class="resume-contact">{contact_rest}</div>'
    html += '<hr style="border:none;border-top:1.5px solid #0f172a;margin:6px 0 10px 0">'

    if resume_data.get("summary"):
        html += '<div class="resume-section">PROFESSIONAL SUMMARY</div>'
        summary_html = _wrap_if(resume_data["summary"], summary_changed)
        html += f'<div class="resume-body">{summary_html}</div>'

    if resume_data.get("skills"):
        html += '<div class="resume-section">SKILLS</div>'
        skills = resume_data["skills"]
        rows = [" · ".join(skills[i:i+8]) for i in range(0, len(skills), 8)]
        for row in rows:
            html += f'<div class="resume-body">{row}</div>'

    if resume_data.get("experience"):
        html += '<div class="resume-section">EXPERIENCE</div>'
        for ei, exp in enumerate(resume_data["experience"]):
            bullet_flags = exp_changes[ei] if ei < len(exp_changes) else []
            html += f'<div style="margin-top:6px;font-size:0.88rem;font-weight:700;color:#0f172a">{exp.get("title","")}</div>'
            html += f'<div style="font-size:0.82rem;color:#475569;margin-bottom:3px">{exp.get("company","")} &nbsp;·&nbsp; {exp.get("dates","")}</div>'
            for bi, b in enumerate(exp.get("bullets", [])):
                flag = bullet_flags[bi] if bi < len(bullet_flags) else False
                bullet_html = _wrap_if(b, flag)
                html += f'<div class="resume-bullet">• {bullet_html}</div>'

    if resume_data.get("education"):
        html += '<div class="resume-section">EDUCATION</div>'
        html += f'<div class="resume-body">{resume_data["education"]}</div>'

    pubs = resume_data.get("publications") or ""
    if isinstance(pubs, list):
        pubs = "\n".join(str(p) for p in pubs)
    if str(pubs).strip():
        html += '<div class="resume-section">PUBLICATIONS</div>'
        for line in str(pubs).splitlines():
            if line.strip():
                html += f'<div class="resume-bullet">• {line.strip()}</div>'

    # Count changed items for the badge
    n_changed = int(summary_changed) + sum(
        sum(1 for f in row if f) for row in exp_changes
    )
    if n_changed:
        label = f"{n_changed} section{'s' if n_changed != 1 else ''} rewritten to match this job"
        html += f'<div style="margin-top:1rem;font-size:0.75rem;color:#94a3b8"><span style="background:#fef9c3;padding:1px 6px;border-radius:3px;border-left:3px solid #f59e0b">&nbsp;</span> {label}</div>'

    html += '</div>'
    return html


def _text_to_resume(text: str, original: dict) -> dict:
    """Parse edited plain text back into a resume_data dict.
    Preserves any keys not covered by the text (e.g. contact_header stays intact)."""
    import re
    result = dict(original)
    lines = text.splitlines()
    section = None
    current_exp = None
    experience = []
    education_lines = []
    summary_lines = []
    skills_line = ""
    publications_lines = []

    for line in lines:
        stripped = line.strip()
        if stripped in ("PROFESSIONAL SUMMARY", "SKILLS", "EXPERIENCE", "EDUCATION", "PUBLICATIONS"):
            if section == "EXPERIENCE" and current_exp:
                experience.append(current_exp)
                current_exp = None
            section = stripped
            continue

        if section == "PROFESSIONAL SUMMARY":
            if stripped:
                summary_lines.append(stripped)
        elif section == "SKILLS":
            if stripped:
                skills_line = stripped
        elif section == "EXPERIENCE":
            if not stripped:
                continue
            # Detect role header: "Title — Company (dates)"
            m = re.match(r'^(.+?)\s*[—–-]\s*(.+?)\s*\((.+?)\)$', stripped)
            if m:
                if current_exp:
                    experience.append(current_exp)
                current_exp = {"title": m.group(1).strip(), "company": m.group(2).strip(),
                               "dates": m.group(3).strip(), "bullets": []}
            elif stripped.startswith("•") and current_exp is not None:
                current_exp["bullets"].append(stripped.lstrip("• ").strip())
        elif section == "EDUCATION":
            if stripped:
                education_lines.append(stripped)
        elif section == "PUBLICATIONS":
            if stripped:
                publications_lines.append(stripped.lstrip("• ").strip())

    if section == "EXPERIENCE" and current_exp:
        experience.append(current_exp)

    if summary_lines:
        result["summary"] = " ".join(summary_lines)
    if skills_line:
        result["skills"] = [s.strip() for s in skills_line.split(",") if s.strip()]
    if experience:
        result["experience"] = experience
    if education_lines:
        result["education"] = "\n".join(education_lines)
    if publications_lines:
        result["publications"] = "\n".join(publications_lines)
    return result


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
        lines.append("")
    pubs = resume_data.get("publications") or ""
    if isinstance(pubs, list):
        pubs = "\n".join(str(p) for p in pubs)
    if str(pubs).strip():
        lines.append("PUBLICATIONS")
        lines.append(str(pubs).strip())
    return "\n".join(lines)


def _generate_resume_api(job: dict) -> tuple[bytes | None, dict | None, dict]:
    """Call /api/generate-resume. Returns (pdf_bytes, resume_data, changes) or (None, None, {}) on error."""
    import base64
    profile = st.session_state.profile
    matched_skills = job.get("matched_skills", [])
    # Use text extracted at upload time (backend pdfplumber) — avoids needing pdfplumber in frontend
    original_text = st.session_state.get("uploaded_resume_text", "") or ""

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
            changes = data.get("changes", {})
            return pdf_bytes, resume_data, changes
        st.error(f"Resume generation failed: {resp.text}")
    except Exception as e:
        st.error(str(e))
    return None, None, {}


def _send_feedback(job: dict, action: str, reject_reason: str | None = None):
    """Send feedback to API, update weights, refresh job list."""
    try:
        resp = httpx.post(
            f"{API_BASE}/feedback",
            json={"job": job, "profile": st.session_state.profile, "action": action, "reject_reason": reject_reason},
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
                jobs = resp2.json()["jobs"]
                rejected = st.session_state.rejected_job_ids
                st.session_state.jobs = (
                    [j for j in jobs if j["job_id"] not in rejected] +
                    [j for j in jobs if j["job_id"] in rejected]
                )
            else:
                # Search didn't run yet — sort the existing list in place
                rejected = st.session_state.rejected_job_ids
                st.session_state.jobs = (
                    [j for j in st.session_state.jobs if j["job_id"] not in rejected] +
                    [j for j in st.session_state.jobs if j["job_id"] in rejected]
                )
            st.rerun()
    except Exception as e:
        st.error(f"Feedback failed: {e}")


# ── Session state defaults ───────────────────────────────────────────────────
defaults = {
    "current_page": "Profile Setup",
    "profile": {},
    "jobs": [],
    "weights": {},
    "feedback_count": 0,
    "selected_skills": [],          # Feature 2: skills multiselect
    "uploaded_pdf_bytes": None,     # Feature 3: raw PDF bytes for resume rewrite
    "uploaded_resume_text": "",     # Feature 3: raw extracted text for tailoring
    "accepted_jobs": [],            # Feature 4/6: list of accepted job dicts
    "accepted_job_ids": set(),      # Feature 5: O(1) lookup
    "rejected_job_ids": set(),      # tracks rejected jobs

    "pending_reject_id": None,      # job awaiting rejection reason
    "pending_reject_job": None,
    "resume_job_ids": set(),        # tracks jobs with generated resumes
    "resumes": {},                  # Feature 7: job_id → {pdf_bytes, resume_text, job_title, company, ts}
    "preview_resume_id": None,      # Feature 8: which resume to preview
    "generated_resume": None,       # legacy key kept for compatibility
    "parsed_resume_filename": None, # tracks which PDF has been parsed to prevent rerun loop
    "new_job_ids": set(),           # job_ids added in most recent refresh (for "New" badge)
    "refresh_banner": None,         # persists refresh result message across st.rerun()
    "sort_order": "match",          # "match" or "date"
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

# Apply any pending programmatic navigation before widgets render
if "_nav_pending" in st.session_state:
    st.session_state.nav_radio = st.session_state.pop("_nav_pending")


# UI REDESIGN — Sidebar
with st.sidebar:
    # Logo + wordmark
    st.markdown("""
    <div style="display:flex;align-items:center;gap:10px;padding:8px 0 4px 0">
        <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" style="width:36px;height:36px;flex-shrink:0">
          <path d="M32 6 C32 6 50 15 50 32 C50 45 42 53 32 57 C22 53 14 45 14 32 C14 15 32 6 32 6Z"
                fill="#0d1929" stroke="#2a3550" stroke-width="1"/>
          <path d="M32 13 C32 13 44 20 44 32 C44 41.5 38.5 47.5 32 50.5
                   C25.5 47.5 20 41.5 20 32 C20 20 32 13 32 13Z"
                stroke="#185FA5" stroke-width="0.75" fill="none"/>
          <path d="M25 30 L32 20 L39 30 L35.5 30 L35.5 42 L28.5 42 L28.5 30 Z" fill="#378ADD"/>
          <path d="M25 30 L32 20 L35.5 30 Z" fill="#85B7EB" opacity="0.6"/>
          <circle cx="32" cy="20" r="2" fill="#85B7EB"/>
        </svg>
        <div>
            <span style="font-size:1.1rem;font-weight:700;color:#e8e8e8">Job</span><span style="font-size:1.1rem;font-weight:700;color:#378ADD">Pilot</span>
            <div style="font-size:0.72rem;color:#64748b;margin-top:1px">Smart job matcher</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<hr style='border-color:#1e2333;margin:10px 0'>", unsafe_allow_html=True)
    st.markdown("<p style='font-size:0.68rem;font-weight:600;text-transform:uppercase;letter-spacing:0.1em;color:#4a5568;margin-bottom:6px'>Navigate</p>", unsafe_allow_html=True)

    _PAGE_OPTIONS = ["Profile Setup", "Job Matches", "Accepted Jobs", "My Resumes", "Resume Preview", "Market Analytics"]
    if "nav_radio" not in st.session_state:
        st.session_state.nav_radio = st.session_state.get("current_page", "Profile Setup")
    page = st.radio(
        "Navigation",
        _PAGE_OPTIONS,
        key="nav_radio",
        label_visibility="collapsed",
    )
    st.session_state.current_page = page

    # Adaptive weights — collapsible at bottom of nav
    if st.session_state.weights:
        st.markdown("<hr style='border-color:#1e2333;margin:14px 0 10px 0'>", unsafe_allow_html=True)
        with st.expander("⚙️ Adaptive Weights", expanded=False):
            labels = {"w1_embedding": "Semantic", "w2_skill": "Skills",
                      "w3_salary": "Salary", "w4_location": "Location",
                      "w5_industry": "Industry", "w6_experience": "Experience"}
            for k, v in st.session_state.weights.items():
                st.progress(float(v), text=f"{labels.get(k, k)}: {v:.2f}")

    # Footer stat chips
    st.markdown("<div style='flex:1'></div>", unsafe_allow_html=True)
    footer_parts = []
    if st.session_state.jobs:
        footer_parts.append(f"<span style='background:#1e2333;padding:2px 8px;border-radius:10px;font-size:0.72rem;color:#94a3b8'>{len(st.session_state.jobs)} matches</span>")
    if st.session_state.accepted_jobs:
        footer_parts.append(f"<span style='background:#1e2333;padding:2px 8px;border-radius:10px;font-size:0.72rem;color:#94a3b8'>{len(st.session_state.accepted_jobs)} accepted</span>")
    if st.session_state.feedback_count:
        footer_parts.append(f"<span style='background:#1e2333;padding:2px 8px;border-radius:10px;font-size:0.72rem;color:#94a3b8'>{st.session_state.feedback_count} feedback</span>")
    if footer_parts:
        st.markdown(f"<hr style='border-color:#1e2333;margin:14px 0 8px 0'><div style='display:flex;flex-wrap:wrap;gap:5px'>{''.join(footer_parts)}</div>", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
# PAGE 1 — Profile Setup
# ═══════════════════════════════════════════════════════════════════════════
if page == "Profile Setup":
    # UI REDESIGN — topbar
    resume_parsed = bool(st.session_state.get("parsed_resume_filename"))
    right = '<span class="jp-topbar-badge jp-topbar-badge-green">✓ Resume parsed</span>' if resume_parsed else ""
    _topbar("Profile Setup", "Your profile", right)

    st.markdown('<div class="page-header"><h1>Your Profile</h1><p>The more detail you provide, the better your matches.</p></div>', unsafe_allow_html=True)

    st.markdown('<p class="section-label" style="margin-bottom:6px">📄 Resume Upload</p>', unsafe_allow_html=True)
    col_up, col_tip = st.columns([1, 1])
    with col_up:
        uploaded = st.file_uploader(
            "Upload your resume to auto-fill the form below",
            type=["pdf"],
            label_visibility="collapsed",
        )
        st.caption("PDF only · Digitally created · Multi-page supported · Export Word/Google Docs as PDF first")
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
                            # Store raw text before merging into profile (raw_text is not a profile field)
                            st.session_state.uploaded_resume_text = parsed.pop("raw_text", "")
                            st.session_state.profile.update(parsed)
                            # Sync parsed skills into the keyed multiselect state
                            current_ms = list(st.session_state.get("skills_ms", st.session_state.selected_skills))
                            existing = set(s.lower() for s in current_ms)
                            for skill in parsed.get("skills", []):
                                if skill.lower() not in existing:
                                    current_ms.append(skill)
                                    existing.add(skill.lower())
                            st.session_state.skills_ms = current_ms
                            st.session_state.selected_skills = current_ms
                            # Fetch this profile's learned weights now that we know who they are
                            try:
                                wr = httpx.post(f"{API_BASE}/weights", json=st.session_state.profile, timeout=5)
                                if wr.status_code == 200:
                                    st.session_state.weights = wr.json()["weights"]
                            except Exception:
                                pass
                            st.session_state.parsed_resume_filename = uploaded.name
                            st.success("Resume parsed! Fields pre-filled below.")
                            st.rerun()
                    except Exception as e:
                        st.warning(f"Could not auto-parse resume: {e}")

    with col_tip:
        st.markdown('<div class="info-box"><strong>How it works</strong><br>Upload your PDF and we extract your skills, experience, and target roles automatically. Review and edit every field before searching.</div>', unsafe_allow_html=True)

    st.markdown("<p style='font-size:0.83rem;color:#64748b;margin-bottom:0.8rem'>Fields marked <span style='color:#ef4444;font-weight:700'>*</span> are required before searching.</p>", unsafe_allow_html=True)
    p = st.session_state.profile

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
        st.markdown("<p class='section-label' style='margin-bottom:4px'>Skills <span style='color:#ef4444'>*</span></p>", unsafe_allow_html=True)

        if "skills_ms" not in st.session_state:
            st.session_state.skills_ms = list(st.session_state.selected_skills)

        extra_skills = [s for s in st.session_state.skills_ms if s not in PREDEFINED_SKILLS]
        all_options = PREDEFINED_SKILLS + extra_skills

        # Wrap in a form so the dropdown doesn't rerun on each click —
        # user can select as many skills as they want then press Apply.
        with st.form("skills_form", clear_on_submit=False):
            chosen = st.multiselect(
                "Pick skills (select as many as you like, then click Apply)",
                options=all_options,
                default=st.session_state.skills_ms,
                label_visibility="collapsed",
            )
            if st.form_submit_button("Apply skills", use_container_width=True):
                st.session_state.skills_ms = chosen
                st.session_state.selected_skills = chosen
                st.rerun()

        # Custom skill add (outside form so it works independently)
        col_custom, col_add = st.columns([3, 1])
        with col_custom:
            custom_input = st.text_input("Add a custom skill", placeholder="e.g. LangChain", label_visibility="collapsed", key="custom_skill_input")
        with col_add:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("Add", key="add_custom_skill"):
                val = custom_input.strip()
                current = list(st.session_state.get("skills_ms", []))
                if val and val not in current:
                    st.session_state.skills_ms = current + [val]
                    st.session_state.selected_skills = st.session_state.skills_ms
                    st.rerun()

        # Chip display
        if st.session_state.selected_skills:
            st.markdown(_skill_chips(st.session_state.selected_skills), unsafe_allow_html=True)
        else:
            st.caption("No skills selected yet.")

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<p class="section-label">Experience</p>', unsafe_allow_html=True)
    experience = st.text_area(
        "Experience (optional)",
        value=p.get("experience", ""),
        placeholder="Describe your roles, companies, dates, and key accomplishments.\nE.g.\nData Analyst, Acme Corp (2022–2024)\n- Built dashboards used by 200+ stakeholders\n- Reduced report turnaround by 40%",
        height=180,
        help="Free-form. If filled, this is used as ground truth for your tailored resume's experience section — the AI will not invent roles beyond what you write here.",
    )

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<p class="section-label">Publications</p>', unsafe_allow_html=True)
    publications = st.text_area(
        "Publications (optional)",
        value=p.get("publications", ""),
        placeholder="List papers, articles, patents, or research.\nE.g.\nSmith, J. et al. (2024). Scalable ML pipelines. NeurIPS.\nPatent US1234567: Distributed data processing system.",
        height=130,
        help="Each entry on its own line. If filled, a Publications section will appear in your generated resume.",
    )

    st.markdown("<hr>", unsafe_allow_html=True)
    st.markdown('<p class="section-label">Job Preferences</p>', unsafe_allow_html=True)
    col3, col4 = st.columns(2)
    with col3:
        salary_min = st.number_input("Minimum Salary (USD)", min_value=0, max_value=500000, value=int(p.get("salary_min", 80000)), step=5000)
        st.markdown("Preferred Locations <span style='color:#ef4444'>\\*</span>", unsafe_allow_html=True)
        st.caption("Defaults to Remote. Add cities like Seattle, New York to also see on-site roles. Type 'Any' to match all US-based and remote jobs.")
        loc_default = ", ".join(p.get("locations", [])) if p.get("locations") else "Remote"
        locations_raw = st.text_input("Preferred Locations", value=loc_default, placeholder="Remote, Seattle, New York...", label_visibility="collapsed")
        preferred_industries = st.text_input("Preferred Industries", value=", ".join(p.get("preferred_industries", [])), placeholder="tech, healthcare, finance...")
    with col4:
        excluded_industries = st.text_input("Excluded Industries", value=", ".join(p.get("excluded_industries", [])), placeholder="defense, military...")
        min_company_size = st.number_input("Min Company Size (employees, 0 = any)", min_value=0, value=int(p.get("min_company_size", 0)), step=10)
        max_years_required = st.number_input(
            "Max years experience required in job postings (0 = any)",
            min_value=0, max_value=40,
            value=int(p.get("max_experience_years", 10)),
            step=1,
            help="Filter out postings that require more experience than this. Set 2 for new grad, 4 for career pivoter, 0 to see all.",
        )

    st.markdown("<hr>", unsafe_allow_html=True)
    st.markdown('<p class="section-label">Filters</p>', unsafe_allow_html=True)
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        needs_visa = st.checkbox("Needs Visa Sponsorship", value=p.get("needs_visa", False))
    with col_b:
        exclude_senior = st.checkbox("Exclude Senior / Staff titles", value=p.get("exclude_senior", False))
    with col_c:
        exclude_junior = st.checkbox("Exclude Junior / Entry titles", value=p.get("exclude_junior", False))

    _JOB_TYPE_OPTIONS = ["Contract", "Temporary", "Part-time", "Freelance", "Internship", "Volunteer", "Unpaid"]
    _default_excl = [t.capitalize() for t in p.get("exclude_job_types", [])]
    exclude_job_types = st.multiselect(
        "Exclude job types",
        options=_JOB_TYPE_OPTIONS,
        default=[t for t in _default_excl if t in _JOB_TYPE_OPTIONS],
        help="Remove these employment types from results. Visa sponsorship automatically excludes Contract, Temporary, Freelance, Part-time.",
    )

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
            "experience": experience,
            "publications": publications,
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
            "max_experience_years": int(max_years_required),
            "exclude_job_types": [t.lower() for t in exclude_job_types],
        }

        with st.spinner("Finding your best matches..."):
            try:
                resp = httpx.post(f"{API_BASE}/search", json={"profile": st.session_state.profile, "top_n": 20}, timeout=60)
                if resp.status_code == 200:
                    data = resp.json()
                    jobs = data["jobs"]
                    rejected = st.session_state.rejected_job_ids
                    st.session_state.jobs = (
                        [j for j in jobs if j["job_id"] not in rejected] +
                        [j for j in jobs if j["job_id"] in rejected]
                    )
                    st.session_state.weights = data["weights_used"]
                    total = data.get("total_candidates", 0)
                    found = len(st.session_state.jobs)
                    if found == 0:
                        st.warning(f"No matches found after filters ({total} candidates retrieved). Try relaxing salary, location, or experience filters.")
                    else:
                        st.session_state.current_page = "Job Matches"
                        st.session_state._nav_pending = "Job Matches"
                        st.rerun()
                else:
                    st.error(f"Search failed: {resp.text}")
            except Exception as e:
                st.error(f"Could not reach API: {e}")


# ═══════════════════════════════════════════════════════════════════════════
# PAGE 2 — Job Matches
# ═══════════════════════════════════════════════════════════════════════════
elif page == "Job Matches":
    # UI REDESIGN — topbar with match count badge
    match_badge = f'<span class="jp-topbar-badge">{len(st.session_state.jobs)} matches loaded</span>' if st.session_state.jobs else ""
    _topbar("Job Matches", "Ranked results", match_badge)

    st.markdown('<div class="page-header"><h1>Your Top Matches</h1><p>Ranked by semantic fit, skill overlap, salary, and location. Accept or reject to teach the system your preferences.</p></div>', unsafe_allow_html=True)

    # Show refresh result banner (persisted across st.rerun)
    if st.session_state.refresh_banner:
        level, msg = st.session_state.refresh_banner
        st.session_state.refresh_banner = None
        getattr(st, level)(msg)

    col_refresh, col_download, _ = st.columns([1.2, 1.2, 5])
    with col_refresh:
        if st.button("🔄 Refresh Jobs"):
            with st.spinner("Fetching latest postings..."):
                try:
                    profile = st.session_state.profile or {}
                    resp = httpx.post(
                        f"{API_BASE}/refresh",
                        json={
                            "target_roles": profile.get("target_roles", []),
                            "locations": profile.get("locations", []),
                        },
                        timeout=60,
                    )
                    if resp.status_code == 200:
                        rdata = resp.json()
                        new_count = rdata.get("new_jobs", 0)
                        dupes = rdata.get("duplicates_skipped", 0)
                        date_range = rdata.get("date_range", "")
                        date_note = f" · postings from {date_range}" if date_range else ""
                        if new_count > 0 and st.session_state.profile:
                            old_ids = {j["job_id"] for j in st.session_state.jobs}
                            sresp = httpx.post(
                                f"{API_BASE}/search",
                                json={"profile": st.session_state.profile, "top_n": 20},
                                timeout=60,
                            )
                            if sresp.status_code == 200:
                                sdata = sresp.json()
                                jobs = sdata["jobs"]
                                rejected = st.session_state.rejected_job_ids
                                st.session_state.jobs = (
                                    [j for j in jobs if j["job_id"] not in rejected] +
                                    [j for j in jobs if j["job_id"] in rejected]
                                )
                                st.session_state.weights = sdata["weights_used"]
                                new_ids = {j["job_id"] for j in st.session_state.jobs} - old_ids
                                st.session_state.new_job_ids = new_ids
                                st.session_state.refresh_banner = ("success",
                                    f"✅ {new_count} new jobs added · {dupes} duplicates skipped{date_note} · "
                                    f"{len(new_ids)} new in your top matches (marked 🆕)")
                            else:
                                st.session_state.refresh_banner = ("success",
                                    f"✅ {new_count} new jobs added · {dupes} duplicates skipped{date_note}. Re-search to see them.")
                        elif new_count == 0:
                            st.session_state.refresh_banner = ("info",
                                f"All {dupes} fetched jobs were already in the index (Bloom Filter deduplicated){date_note}.")
                        else:
                            st.session_state.refresh_banner = ("success",
                                f"✅ {new_count} new jobs added · {dupes} duplicates skipped{date_note}. Fill in your profile and search.")
                        st.rerun()
                    else:
                        st.error("Refresh failed.")
                except Exception as e:
                    st.error(str(e))

    with col_download:
        if st.session_state.jobs:
            export_records = [
                {
                    "title": j.get("title", ""),
                    "company": j.get("company", ""),
                    "location": j.get("location", ""),
                    "salary_min": j.get("salary_min", 0),
                    "salary_max": j.get("salary_max", 0),
                    "description": j.get("description", ""),
                    "url": j.get("url", ""),
                    "match_score": round(j.get("score", 0), 3),
                    "matched_skills": j.get("matched_skills", []),
                    "explanation": j.get("explanation", ""),
                }
                for j in st.session_state.jobs
            ]
            st.download_button(
                "⬇️ Export JSON",
                data=json.dumps(export_records, indent=2),
                file_name="jobpilot_matches.json",
                mime="application/json",
            )

    if not st.session_state.jobs:
        st.markdown('<div class="info-box" style="margin-top:2rem">No matches loaded yet. Go to <strong>Profile Setup</strong> and click <strong>Find My Best Matches</strong>.</div>', unsafe_allow_html=True)
    else:
        # CHANGE: Target role boost label
        target_roles_display = st.session_state.profile.get("target_roles", [])
        if target_roles_display:
            roles_str = " · ".join(target_roles_display)
            st.markdown(f"<p style='color:#1d4ed8;font-size:0.85rem;margin-bottom:0.5rem'>🎯 Boosting: <strong>{roles_str}</strong> roles (+15% score for title matches)</p>", unsafe_allow_html=True)

        from datetime import datetime as _dt, timedelta as _td
        display_jobs = list(st.session_state.jobs)

        st.markdown(f"<p style='color:#64748b;font-size:0.9rem;margin-bottom:1rem'>Showing <strong>{len(display_jobs)}</strong> matches · Feedback re-ranks results in real time</p>", unsafe_allow_html=True)

        # Industry preference notice
        pref_industries = st.session_state.profile.get("preferred_industries", [])
        if pref_industries:
            has_industry_match = any(
                j.get("score_breakdown", {}).get("industry_score", 0.5) >= 1.0
                for j in st.session_state.jobs
            )
            if not has_industry_match:
                pref_str = ", ".join(pref_industries)
                st.info(f"No top matches found in your preferred industries ({pref_str}). Showing best results from all industries — you can broaden your search or adjust filters.")

        for i, job in enumerate(display_jobs):
            job_id = job["job_id"]
            is_accepted = job_id in st.session_state.accepted_job_ids
            is_rejected = job_id in st.session_state.rejected_job_ids
            is_actioned = is_accepted or is_rejected

            # UI REDESIGN — card class based on action state
            score_pct = int(job["score"] * 100)
            sc = _score_class(job["score"])
            salary_str = (
                f"${job['salary_min']:,.0f} – ${job['salary_max']:,.0f}" if job.get("salary_max")
                else (f"${job['salary_min']:,.0f}+" if job.get("salary_min") else "Salary not listed")
            )
            remote_str = "Remote" if job.get("remote") else job.get("location", "Location not listed")
            exp_years = job.get("experience_years", 0)
            title_lower = job.get("title", "").lower()
            if exp_years:
                exp_str = f"{exp_years}+ yrs req'd"
            elif any(kw in title_lower for kw in ("staff", "principal", "director", "vp", "head of")):
                exp_str = "Senior-level (8+ yrs)"
            elif any(kw in title_lower for kw in ("senior", "sr.", "sr ")):
                exp_str = "Senior (5+ yrs)"
            elif any(kw in title_lower for kw in ("lead",)):
                exp_str = "Lead (4+ yrs)"
            elif any(kw in title_lower for kw in ("junior", "entry", "associate", "intern")):
                exp_str = "Entry level"
            else:
                exp_str = "Exp not specified"

            if is_accepted:
                card_class = "jp-card-accepted"
            elif is_rejected:
                card_class = "jp-card-rejected"
            else:
                card_class = "jp-card"

            if is_accepted:
                status_html = '<span class="accepted-badge">✓ Accepted</span>'
            elif is_rejected:
                status_html = '<span style="display:inline-block;background:#fee2e2;color:#991b1b;border:1px solid #fca5a5;border-radius:20px;padding:2px 12px;font-size:0.82rem;font-weight:600">✗ Rejected</span>'
            else:
                status_html = ""

            is_new = job_id in st.session_state.new_job_ids
            new_badge = '<span style="display:inline-block;background:#dcfce7;color:#15803d;border:1px solid #86efac;border-radius:20px;padding:2px 9px;font-size:0.78rem;font-weight:600;margin-left:4px">🆕 New</span>' if is_new else ""

            # CHANGE: compute posted_date display string for this card
            posted_raw = job.get("posted_date", "")
            if posted_raw:
                try:
                    from datetime import datetime as _dt2
                    _pd_dt = _dt2.strptime(posted_raw[:10], "%Y-%m-%d")
                    _days_ago = (_dt2.utcnow() - _pd_dt).days
                    if _days_ago == 0:
                        posted_str = "Posted today"
                    elif _days_ago == 1:
                        posted_str = "Posted yesterday"
                    elif _days_ago <= 30:
                        posted_str = f"Posted {_days_ago}d ago"
                    else:
                        posted_str = f"Posted {_pd_dt.strftime('%b %d')}"
                except ValueError:
                    posted_str = f"Posted {posted_raw[:10]}"
            else:
                posted_str = "Date unknown"

            col_info, col_actions = st.columns([4, 1])
            with col_info:
                # Determine left-border style from action state
                if is_accepted:
                    border = "border-left:3px solid #639922;padding-left:10px;background:#fafff6;border-radius:0 6px 6px 0"
                elif is_rejected:
                    border = "border-left:3px solid #dc2626;padding-left:10px;background:#fff8f8;border-radius:0 6px 6px 0"
                else:
                    border = ""
                st.markdown(f"""
                <div style="{border}margin-bottom:0.25rem">
                    <div style="margin-bottom:0.2rem">
                        <span class="job-title">{job['title']}</span>
                        <span class="score-badge {sc}">{score_pct}% match</span>
                        {new_badge}&nbsp;{status_html}
                    </div>
                    <div class="job-meta">
                        🏢 <strong style="color:#374151">{job['company']}</strong> &nbsp;·&nbsp;
                        {"🌐 " if job.get("remote") else "📍 "}{remote_str} &nbsp;·&nbsp;
                        💰 {salary_str} &nbsp;·&nbsp;
                        🎯 {exp_str} &nbsp;·&nbsp;
                        <span style="color:#94a3b8;font-size:0.82rem">{posted_str}</span>
                    </div>
                </div>
                """, unsafe_allow_html=True)

                if job.get("matched_skills"):
                    st.markdown(_skill_chips(job["matched_skills"][:6]), unsafe_allow_html=True)

                with st.expander("Why ranked here?"):
                    bullets = job.get("explanation_bullets", []) or ["Matched based on overall profile similarity."]
                    import re as _re
                    def _bold(t): return _re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
                    items = "".join(f'<li style="margin-bottom:6px">{_bold(b)}</li>' for b in bullets)
                    st.markdown(f'<ul style="margin:4px 0 4px 0;padding-left:1.2rem;font-size:0.9rem;color:#1e293b">{items}</ul>', unsafe_allow_html=True)
                    if job.get("flag"):
                        st.warning(job["flag"])

                if job.get("url"):
                    st.markdown(f"[View Job Posting ↗]({job['url']})")

            with col_actions:
                st.markdown("<div style='height:0.3rem'></div>", unsafe_allow_html=True)

                pending_this = st.session_state.pending_reject_id == job_id

                if is_actioned and not pending_this:
                    if is_accepted:
                        st.markdown("<p style='color:#3b6d11;font-size:0.82rem;font-weight:600;text-align:center;margin:0'>✓ Accepted</p>", unsafe_allow_html=True)
                    elif is_rejected:
                        st.markdown("<p style='color:#dc2626;font-size:0.82rem;font-weight:600;text-align:center;margin:0'>✗ Rejected</p>", unsafe_allow_html=True)
                elif pending_this:
                    st.markdown("<p style='color:#dc2626;font-size:0.75rem;font-weight:600;text-align:center;margin:0 0 4px 0'>Why rejected?</p>", unsafe_allow_html=True)
                    r1, r2 = st.columns(2)
                    with r1:
                        if st.button("📍 Location", key=f"reason_loc_{i}", use_container_width=True):
                            st.session_state.pending_reject_id = None
                            st.session_state.pending_reject_job = None
                            _send_feedback(job, "reject", "location")
                        if st.button("🛠 Skills", key=f"reason_skill_{i}", use_container_width=True):
                            st.session_state.pending_reject_id = None
                            st.session_state.pending_reject_job = None
                            _send_feedback(job, "reject", "skills")
                    with r2:
                        if st.button("💰 Salary", key=f"reason_sal_{i}", use_container_width=True):
                            st.session_state.pending_reject_id = None
                            st.session_state.pending_reject_job = None
                            _send_feedback(job, "reject", "salary")
                        if st.button("🎯 Role fit", key=f"reason_role_{i}", use_container_width=True):
                            st.session_state.pending_reject_id = None
                            st.session_state.pending_reject_job = None
                            _send_feedback(job, "reject", "role_fit")
                    if st.button("Skip →", key=f"reason_skip_{i}", use_container_width=True):
                        st.session_state.pending_reject_id = None
                        st.session_state.pending_reject_job = None
                        _send_feedback(job, "reject", None)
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
                        st.session_state.pending_reject_id = job_id
                        st.session_state.pending_reject_job = dict(job)
                        st.rerun()


            st.markdown("<hr>", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
# PAGE 3 — Accepted Jobs
# ═══════════════════════════════════════════════════════════════════════════
elif page == "Accepted Jobs":
    # UI REDESIGN — topbar
    _topbar("Accepted Jobs", f"{len(st.session_state.accepted_jobs)} roles")

    st.markdown('<div class="page-header"><h1>Accepted Jobs</h1><p>Roles you\'ve saved. Generate a tailored resume for any of them.</p></div>', unsafe_allow_html=True)

    if not st.session_state.accepted_jobs:
        st.markdown('<div style="text-align:center;padding:3rem 0;color:#94a3b8"><div style="font-size:2rem;margin-bottom:0.5rem">📋</div><div style="font-weight:600;color:#64748b">No accepted jobs yet</div><div style="font-size:0.88rem;margin-top:0.3rem">Go to <strong>Job Matches</strong> and click ✅ Accept on roles you like</div></div>', unsafe_allow_html=True)
    else:
        for job in st.session_state.accepted_jobs:
            job_id = job["job_id"]
            score_pct = int(job.get("score", 0) * 100)
            sc = _score_class(job.get("score", 0))
            salary_str = (
                f"${job['salary_min']:,.0f} – ${job['salary_max']:,.0f}" if job.get("salary_max")
                else (f"${job['salary_min']:,.0f}+" if job.get("salary_min") else "Salary not listed")
            )

            col_av, col_info, col_btn = st.columns([0.06, 0.72, 0.22])
            with col_av:
                st.markdown(_avatar(job.get("company", "?")), unsafe_allow_html=True)
            with col_info:
                st.markdown(f"""
                <div style="margin-bottom:0.15rem">
                    <span class="job-title">{job['title']}</span>
                    <span class="score-badge {sc}">{score_pct}% match</span>
                </div>
                <div class="job-meta">
                    🏢 <strong style="color:#374151">{job['company']}</strong> &nbsp;·&nbsp;
                    💰 {salary_str} &nbsp;·&nbsp;
                    🕐 {job.get('accepted_at', '')}
                </div>
                """, unsafe_allow_html=True)
            with col_btn:
                already_generated = job_id in st.session_state.resumes
                btn_label = "🔄 Regenerate" if already_generated else "📄 Generate Resume"
                if st.button(btn_label, key=f"gen_accepted_{job_id}", type="primary", use_container_width=True):
                    with st.spinner("Generating tailored resume..."):
                        pdf_bytes, resume_data, changes = _generate_resume_api(job)
                        if pdf_bytes:
                            st.session_state.resumes[job_id] = {
                                "pdf_bytes": pdf_bytes,
                                "resume_text": resume_data or {},
                                "changes": changes,
                                "job_title": job["title"],
                                "company": job["company"],
                                "timestamp": datetime.now().strftime("%b %d, %Y %H:%M"),
                            }
                            st.session_state.preview_resume_id = job_id
                            st.session_state.current_page = "Resume Preview"
                            st.session_state._nav_pending = "Resume Preview"
                            st.rerun()

            # Skills matched + explanation instead of truncated description
            matched = job.get("matched_skills", [])
            bullets = job.get("explanation_bullets", [])
            url = job.get("url", "")
            detail_parts = []
            if matched:
                chips = " ".join(
                    f'<span style="display:inline-block;background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe;border-radius:20px;padding:1px 10px;font-size:0.78rem;margin:2px 3px 2px 0">✓ {s}</span>'
                    for s in matched[:8]
                )
                detail_parts.append(f'<div style="margin:6px 0 4px 0">{chips}</div>')
            if bullets:
                import re as _re2
                def _bold2(t): return _re2.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
                bullet_html = "".join(
                    f'<li style="font-size:0.82rem;color:#475569;margin-bottom:2px">{_bold2(b)}</li>'
                    for b in bullets
                )
                detail_parts.append(f'<ul style="margin:4px 0 6px 0;padding-left:1.1rem">{bullet_html}</ul>')
            if url:
                detail_parts.append(f'<div style="margin-top:4px"><a href="{url}" target="_blank" style="font-size:0.83rem;color:#1d4ed8;font-weight:600">Apply →</a></div>')
            if detail_parts:
                st.markdown("".join(detail_parts), unsafe_allow_html=True)
            st.markdown("<hr>", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
# PAGE 4 — My Resumes
# ═══════════════════════════════════════════════════════════════════════════
elif page == "My Resumes":
    # UI REDESIGN — topbar
    _topbar("My Resumes", f"{len(st.session_state.resumes)} generated")

    st.markdown('<div class="page-header"><h1>My Resumes</h1><p>All your AI-tailored resumes. Preview, edit, or download.</p></div>', unsafe_allow_html=True)

    if not st.session_state.resumes:
        st.markdown('<div style="text-align:center;padding:3rem 0;color:#94a3b8"><div style="font-size:2rem;margin-bottom:0.5rem">📄</div><div style="font-weight:600;color:#64748b">No resumes yet</div><div style="font-size:0.88rem;margin-top:0.3rem">Accept a job and click <strong>Generate Resume</strong></div></div>', unsafe_allow_html=True)
    else:
        # UI REDESIGN — 2-column card grid
        resume_items = list(st.session_state.resumes.items())
        for row_start in range(0, len(resume_items), 2):
            col_left, col_right = st.columns(2)
            for col, idx in zip([col_left, col_right], [row_start, row_start + 1]):
                if idx >= len(resume_items):
                    break
                job_id, resume = resume_items[idx]
                with col:
                    st.markdown(f"""
                    <div style="background:#fff;border:0.5px solid #eaecf0;border-radius:9px;padding:1rem 1.1rem;box-shadow:0 1px 4px rgba(0,0,0,0.05);margin-bottom:0.5rem">
                        <div style="font-size:0.95rem;font-weight:700;color:#0f172a;margin-bottom:0.15rem">{resume['job_title']}</div>
                        <div class="job-meta">🏢 {resume['company']}<br>🕐 {resume['timestamp']}</div>
                    </div>
                    """, unsafe_allow_html=True)
                    btn1, btn2 = st.columns(2)
                    with btn1:
                        if st.button("👁 Preview", key=f"preview_{job_id}", use_container_width=True):
                            st.session_state.preview_resume_id = job_id
                            st.session_state.current_page = "Resume Preview"
                            st.session_state._nav_pending = "Resume Preview"
                            st.rerun()
                    with btn2:
                        st.download_button(
                            "⬇️ Download",
                            data=resume["pdf_bytes"],
                            file_name=f"resume_{resume['job_title'].replace(' ', '_')[:30]}_{resume['company'][:20]}.pdf",
                            mime="application/pdf",
                            key=f"dl_{job_id}",
                            use_container_width=True,
                        )
                    accepted_job = next((j for j in st.session_state.accepted_jobs if j["job_id"] == job_id), None)
                    if accepted_job:
                        if st.button("🔄 Regenerate", key=f"regen_{job_id}", use_container_width=True):
                            with st.spinner("Regenerating..."):
                                pdf_bytes, resume_data, changes = _generate_resume_api(accepted_job)
                                if pdf_bytes:
                                    st.session_state.resumes[job_id]["pdf_bytes"] = pdf_bytes
                                    st.session_state.resumes[job_id]["resume_text"] = resume_data or {}
                                    st.session_state.resumes[job_id]["changes"] = changes
                                    st.session_state.resumes[job_id]["timestamp"] = datetime.now().strftime("%b %d, %Y %H:%M")
                                    st.success("Regenerated!")
                                    st.rerun()


# ═══════════════════════════════════════════════════════════════════════════
# PAGE 5 — Resume Preview
# ═══════════════════════════════════════════════════════════════════════════
elif page == "Resume Preview":
    # UI REDESIGN — topbar
    _topbar("Resume Preview", "Review before downloading")

    st.markdown('<div class="page-header"><h1>Resume Preview</h1><p>Review your tailored resume. Edit the text if needed, then download.</p></div>', unsafe_allow_html=True)

    if not st.session_state.resumes:
        st.markdown('<div style="text-align:center;padding:3rem 0;color:#94a3b8"><div style="font-size:2rem;margin-bottom:0.5rem">👁</div><div style="font-weight:600;color:#64748b">Nothing to preview yet</div><div style="font-size:0.88rem;margin-top:0.3rem">Go to <strong>Accepted Jobs</strong> or <strong>Job Matches</strong> and generate a resume.</div></div>', unsafe_allow_html=True)
    else:
        # Determine which resume to show
        preview_id = st.session_state.preview_resume_id
        resume_ids = list(st.session_state.resumes.keys())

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

        # UI REDESIGN — context line + download below preview
        st.markdown(f"<p style='color:#64748b;font-size:0.88rem;margin-bottom:1rem'>Previewing resume for <strong>{resume['job_title']}</strong> at <strong>{resume['company']}</strong> · Generated {resume['timestamp']}</p>", unsafe_allow_html=True)

        resume_data = resume.get("resume_text")
        if resume_data and isinstance(resume_data, dict) and resume_data.get("contact_header"):
            col_preview, col_edit = st.columns([1, 1])
            with col_preview:
                st.markdown('<p class="section-label">Preview</p>', unsafe_allow_html=True)
                changes = resume.get("changes", {})
                # UI REDESIGN — A4 paper wrapper
                st.markdown('<div class="jp-a4-wrapper">', unsafe_allow_html=True)
                st.markdown(_resume_preview_html(resume_data, changes), unsafe_allow_html=True)
                st.markdown('</div>', unsafe_allow_html=True)
                # Download sits below the preview
                st.download_button(
                    "⬇️ Download PDF",
                    data=resume["pdf_bytes"],
                    file_name=f"resume_{resume['job_title'].replace(' ','_')[:30]}.pdf",
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True,
                )
            with col_edit:
                st.markdown('<p class="section-label">Edit resume text</p>', unsafe_allow_html=True)
                edit_key = f"resume_edit_{selected_id}"
                if edit_key not in st.session_state:
                    st.session_state[edit_key] = _resume_to_text(resume_data)
                edited_text = st.text_area(
                    "Resume plain text",
                    height=580,
                    label_visibility="collapsed",
                    key=edit_key,
                )
                col_apply, col_reset = st.columns(2)
                with col_apply:
                    if st.button("✅ Apply edits & refresh PDF", use_container_width=True, type="primary"):
                        with st.spinner("Rebuilding PDF…"):
                            updated_data = _text_to_resume(edited_text, resume_data)
                            try:
                                resp = httpx.post(
                                    f"{API_BASE}/rebuild-resume-pdf",
                                    json=updated_data,
                                    timeout=30,
                                )
                                if resp.status_code == 200:
                                    import base64 as _b64
                                    new_pdf = _b64.b64decode(resp.json()["pdf_b64"])
                                    st.session_state.resumes[selected_id]["pdf_bytes"] = new_pdf
                                    st.session_state.resumes[selected_id]["resume_text"] = updated_data
                                    st.success("PDF updated — download the new version above.")
                                    st.rerun()
                                else:
                                    st.error(f"Rebuild failed: {resp.text}")
                            except Exception as _e:
                                st.error(f"Could not reach API: {_e}")
                with col_reset:
                    if st.button("↺ Reset to original", use_container_width=True):
                        st.session_state[edit_key] = _resume_to_text(resume_data)
                        st.rerun()
                st.caption("Edit any section above, then click Apply to regenerate the PDF.")
        else:
            col_dl, _ = st.columns([1, 3])
            with col_dl:
                st.download_button(
                    "⬇️ Download PDF",
                    data=resume["pdf_bytes"],
                    file_name=f"resume_{resume['job_title'].replace(' ','_')[:30]}.pdf",
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True,
                )
            st.markdown('<div class="info-box">Resume PDF generated. Download above to view the formatted version.</div>', unsafe_allow_html=True)

        st.caption("Review this resume carefully before sending. AI-generated content should be verified for accuracy.")


# ═══════════════════════════════════════════════════════════════════════════
# PAGE 6 — Market Analytics
# ═══════════════════════════════════════════════════════════════════════════
elif page == "Market Analytics":
    import pandas as pd
    import altair as alt

    _topbar("Market Analytics", "42,000+ indexed postings")
    st.markdown('<div class="page-header"><h1>Market Analytics</h1><p>Aggregate insights computed from 42,000+ indexed job postings. Updates automatically after each Refresh Jobs.</p></div>', unsafe_allow_html=True)

    try:
        resp = httpx.get(f"{API_BASE}/analytics", timeout=30)
        if resp.status_code != 200:
            st.error("Could not load analytics.")
            st.stop()
        data = resp.json()
    except Exception as e:
        st.error(f"Could not reach API: {e}")
        st.stop()

    remote  = data["remote_vs_onsite"].get("remote", 0)
    onsite  = data["remote_vs_onsite"].get("onsite", 0)
    total   = max(data["total_jobs"], 1)
    remote_pct = int(remote / total * 100)
    avg_sal = data.get("avg_salary", 0)

    # ── Metric cards ────────────────────────────────────────────────────────
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(f'<div class="metric-card"><div class="metric-value">{data["total_jobs"]:,}</div><div class="metric-label">Total Jobs Indexed</div></div>', unsafe_allow_html=True)
    with c2:
        st.markdown(f'<div class="metric-card"><div class="metric-value">{remote:,}</div><div class="metric-label">Remote Positions ({remote_pct}%)</div></div>', unsafe_allow_html=True)
    with c3:
        st.markdown(f'<div class="metric-card"><div class="metric-value">{onsite:,}</div><div class="metric-label">On-site Positions</div></div>', unsafe_allow_html=True)
    with c4:
        avg_str = f"${avg_sal:,.0f}" if avg_sal else "N/A"
        st.markdown(f'<div class="metric-card"><div class="metric-value">{avg_str}</div><div class="metric-label">Avg Listed Salary</div></div>', unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Row 1: Skills | Salary ───────────────────────────────────────────────
    col_skills, col_salary = st.columns(2)

    with col_skills:
        st.markdown('<p class="section-label">Top In-Demand Skills</p>', unsafe_allow_html=True)
        st.caption("Counted from job description text across all postings")
        if data.get("top_skills"):
            df_skills = pd.DataFrame(data["top_skills"])
            chart = (
                alt.Chart(df_skills)
                .mark_bar(color="#1d4ed8")
                .encode(
                    x=alt.X("count:Q", title="Number of Job Postings"),
                    y=alt.Y("skill:N", sort="-x", title="Skill"),
                    tooltip=[
                        alt.Tooltip("skill:N", title="Skill"),
                        alt.Tooltip("count:Q", title="Postings"),
                    ],
                )
                .properties(height=460)
            )
            st.altair_chart(chart, use_container_width=True)
        else:
            st.info("No skill data available.")

    with col_salary:
        st.markdown('<p class="section-label">Salary Distribution</p>', unsafe_allow_html=True)
        st.caption("Jobs with listed salary between $20K–$300K")
        if data.get("salary_distribution"):
            df_sal = pd.DataFrame(data["salary_distribution"])
            chart = (
                alt.Chart(df_sal)
                .mark_bar(color="#059669")
                .encode(
                    x=alt.X("range:N", sort=None, title="Salary Range (USD)",
                            axis=alt.Axis(labelAngle=-40)),
                    y=alt.Y("count:Q", title="Number of Jobs"),
                    tooltip=[
                        alt.Tooltip("range:N", title="Salary Range"),
                        alt.Tooltip("count:Q", title="Jobs"),
                    ],
                )
                .properties(height=460)
            )
            st.altair_chart(chart, use_container_width=True)
        else:
            st.info("No salary data available.")

    st.markdown("<hr>", unsafe_allow_html=True)

    # ── Row 2: US Locations ──────────────────────────────────────────────────
    st.markdown('<p class="section-label">Top US Hiring Locations</p>', unsafe_allow_html=True)
    st.caption("US cities and remote postings only — international postings excluded")
    if data.get("jobs_by_location"):
        df_loc = pd.DataFrame(data["jobs_by_location"])
        chart = (
            alt.Chart(df_loc)
            .mark_bar(color="#7c3aed")
            .encode(
                x=alt.X("count:Q", title="Number of Job Postings"),
                y=alt.Y("location:N", sort="-x", title="Location"),
                tooltip=[
                    alt.Tooltip("location:N", title="Location"),
                    alt.Tooltip("count:Q", title="Postings"),
                ],
            )
            .properties(height=380)
        )
        st.altair_chart(chart, use_container_width=True)
    else:
        st.info("No location data available.")
