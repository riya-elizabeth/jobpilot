"""
JobPilot — Streamlit UI
4 screens: Profile Setup | Job Matches | Resume Preview | Market Analytics
"""
import io
import json
import os

import httpx
import streamlit as st

API_BASE = os.getenv("API_BASE", "http://localhost:8000/api")

st.set_page_config(
    page_title="JobPilot",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)

def _send_feedback(job: dict, action: str):
    """Send feedback to API and refresh job list."""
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


# ── Session state defaults ──────────────────────────────────────────────────
if "profile" not in st.session_state:
    st.session_state.profile = {}
if "jobs" not in st.session_state:
    st.session_state.jobs = []
if "generated_resume" not in st.session_state:
    st.session_state.generated_resume = None
if "weights" not in st.session_state:
    st.session_state.weights = {}
if "feedback_count" not in st.session_state:
    st.session_state.feedback_count = 0


# ── Sidebar navigation ──────────────────────────────────────────────────────
with st.sidebar:
    st.title("🧭 JobPilot")
    st.caption("Smart Job Matcher & Resume Builder")
    st.divider()
    page = st.radio(
        "Navigation",
        ["Profile Setup", "Job Matches", "Resume Preview", "Market Analytics"],
        label_visibility="collapsed",
    )
    st.divider()
    if st.session_state.weights:
        st.caption("**Current Scorer Weights**")
        for k, v in st.session_state.weights.items():
            label = k.replace("w1_", "").replace("w2_", "").replace("w3_", "").replace("w4_", "").replace("w5_", "")
            st.progress(v, text=f"{label}: {v:.2f}")
    if st.session_state.feedback_count:
        st.caption(f"Feedback rounds: {st.session_state.feedback_count}")


# ═══════════════════════════════════════════════════════════════════════════
# PAGE 1: Profile Setup
# ═══════════════════════════════════════════════════════════════════════════
if page == "Profile Setup":
    st.header("Your Profile")
    st.caption("Upload your resume and fill in your preferences. Your profile is used to match and rank jobs.")

    col1, col2 = st.columns([1, 1])
    with col1:
        uploaded = st.file_uploader("Upload Resume (PDF)", type=["pdf"])
        if uploaded:
            with st.spinner("Parsing resume..."):
                try:
                    resp = httpx.post(
                        f"{API_BASE.replace('/api', '')}/parse-resume",
                        files={"file": (uploaded.name, uploaded.getvalue(), "application/pdf")},
                        timeout=30,
                    )
                    if resp.status_code == 200:
                        parsed = resp.json()
                        st.session_state.profile.update(parsed)
                        st.success("Resume parsed!")
                except Exception as e:
                    st.warning(f"Could not auto-parse resume: {e}")

    with col2:
        st.info("Or fill in manually below — fields pre-filled if resume parsed successfully.")

    st.divider()

    p = st.session_state.profile
    col1, col2 = st.columns(2)

    with col1:
        name = st.text_input("Full Name", value=p.get("name", ""))
        current_title = st.text_input("Current Title", value=p.get("current_title", ""))
        years_exp = st.number_input("Years of Experience", min_value=0, max_value=40,
                                     value=p.get("years_experience", 0), step=1)
        education = st.text_input("Education", value=p.get("education", ""),
                                   placeholder="e.g. MSBA, UC Davis, 2026")
        skills_raw = st.text_area("Skills (comma-separated)",
                                   value=", ".join(p.get("skills", [])),
                                   placeholder="Python, SQL, PyTorch, Spark...")
        target_roles = st.text_input("Target Roles (comma-separated)",
                                      value=", ".join(p.get("target_roles", [])),
                                      placeholder="ML Engineer, Data Scientist...")

    with col2:
        salary_min = st.number_input("Minimum Salary ($)", min_value=0, max_value=500000,
                                      value=int(p.get("salary_min", 80000)), step=5000)
        locations_raw = st.text_input("Preferred Locations (comma-separated)",
                                       value=", ".join(p.get("locations", [])),
                                       placeholder="Remote, Bay Area, New York...")
        preferred_industries = st.text_input("Preferred Industries",
                                              value=", ".join(p.get("preferred_industries", [])),
                                              placeholder="tech, healthcare, finance...")
        excluded_industries = st.text_input("Excluded Industries (dealbreakers)",
                                             value=", ".join(p.get("excluded_industries", [])),
                                             placeholder="defense, military...")
        min_company_size = st.number_input("Min Company Size (employees, 0 = any)",
                                            min_value=0, value=int(p.get("min_company_size", 0)), step=10)

        st.caption("**Filters**")
        col_a, col_b, col_c = st.columns(3)
        with col_a:
            needs_visa = st.checkbox("Needs Visa Sponsorship", value=p.get("needs_visa", False))
        with col_b:
            exclude_senior = st.checkbox("Exclude Senior/Staff titles", value=p.get("exclude_senior", False))
        with col_c:
            exclude_junior = st.checkbox("Exclude Junior/Entry titles", value=p.get("exclude_junior", False))

    if st.button("Save Profile & Find Jobs", type="primary"):
        skills = [s.strip() for s in skills_raw.split(",") if s.strip()]
        locations = [loc.strip() for loc in locations_raw.split(",") if loc.strip()]
        pref_ind = [i.strip() for i in preferred_industries.split(",") if i.strip()]
        excl_ind = [i.strip() for i in excluded_industries.split(",") if i.strip()]
        roles = [r.strip() for r in target_roles.split(",") if r.strip()]

        st.session_state.profile = {
            "name": name,
            "current_title": current_title,
            "skills": skills,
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
                resp = httpx.post(
                    f"{API_BASE}/search",
                    json={"profile": st.session_state.profile, "top_n": 20},
                    timeout=60,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    st.session_state.jobs = data["jobs"]
                    st.session_state.weights = data["weights_used"]
                    total = data.get("total_candidates", 0)
                    found = len(st.session_state.jobs)
                    if found == 0:
                        st.warning(f"0 matches after filters ({total} candidates retrieved). Try relaxing salary, location, or experience filters.")
                    else:
                        st.success(f"Found {found} matches ({total} candidates before ranking)! Go to **Job Matches**.")
                else:
                    st.error(f"Search failed: {resp.text}")
            except Exception as e:
                st.error(f"Could not reach API: {e}")


# ═══════════════════════════════════════════════════════════════════════════
# PAGE 2: Job Matches
# ═══════════════════════════════════════════════════════════════════════════
elif page == "Job Matches":
    st.header("Your Top Job Matches")

    col_refresh, col_download, col_spacer = st.columns([1, 1, 4])
    with col_refresh:
        if st.button("🔄 Refresh Jobs (Live)"):
            with st.spinner("Fetching latest postings..."):
                try:
                    resp = httpx.post(f"{API_BASE}/refresh", timeout=60)
                    if resp.status_code == 200:
                        data = resp.json()
                        st.success(f"Added {data.get('new_jobs', 0)} new jobs!")
                    else:
                        st.error("Refresh failed")
                except Exception as e:
                    st.error(str(e))

    with col_download:
        if st.session_state.jobs:
            job_ids = ",".join(j["job_id"] for j in st.session_state.jobs)
            try:
                resp = httpx.get(f"{API_BASE}/download-jobs", params={"job_ids": job_ids}, timeout=30)
                if resp.status_code == 200:
                    st.download_button(
                        "⬇️ Download CSV",
                        data=resp.content,
                        file_name="jobpilot_matches.csv",
                        mime="text/csv",
                    )
            except Exception:
                pass

    if not st.session_state.jobs:
        st.info("No matches yet. Go to **Profile Setup** and save your profile.")
    else:
        st.caption(f"Showing {len(st.session_state.jobs)} matches · Feedback teaches the system your preferences")

        for i, job in enumerate(st.session_state.jobs):
            with st.container(border=True):
                col_info, col_actions = st.columns([3, 1])

                with col_info:
                    salary_str = (
                        f"${job['salary_min']:,.0f}–${job['salary_max']:,.0f}"
                        if job.get("salary_max")
                        else (f"${job['salary_min']:,.0f}+" if job.get("salary_min") else "Salary not listed")
                    )
                    remote_badge = "🌐 Remote" if job.get("remote") else f"📍 {job.get('location', '')}"
                    score_pct = int(job["score"] * 100)

                    st.markdown(f"### {job['title']}")
                    st.markdown(f"**{job['company']}** · {remote_badge} · {salary_str} · Match: **{score_pct}%**")

                    if job.get("matched_skills"):
                        st.caption("Matching skills: " + " · ".join(job["matched_skills"][:6]))

                    with st.expander("💡 Why ranked here?"):
                        st.write(job.get("explanation", ""))
                        if job.get("flag"):
                            st.warning(job["flag"])

                    if job.get("url"):
                        st.markdown(f"[View Job Posting ↗]({job['url']})")

                with col_actions:
                    st.markdown("<br>", unsafe_allow_html=True)

                    if st.button("✅ Accept", key=f"accept_{i}"):
                        _send_feedback(job, "accept")

                    if st.button("❌ Reject", key=f"reject_{i}"):
                        _send_feedback(job, "reject")

                    if st.button("⏭ Skip", key=f"skip_{i}"):
                        _send_feedback(job, "skip")

                    if st.button("📄 Generate Resume", key=f"resume_{i}", type="primary"):
                        with st.spinner("Generating tailored resume..."):
                            try:
                                resp = httpx.post(
                                    f"{API_BASE}/generate-resume",
                                    json={
                                        "profile": st.session_state.profile,
                                        "job": job,
                                        "matched_skills": job.get("matched_skills", []),
                                    },
                                    timeout=60,
                                )
                                if resp.status_code == 200:
                                    st.session_state.generated_resume = resp.content
                                    st.success("Resume generated! Go to **Resume Preview**.")
                                else:
                                    st.error("Resume generation failed")
                            except Exception as e:
                                st.error(str(e))


# ═══════════════════════════════════════════════════════════════════════════
# PAGE 3: Resume Preview
# ═══════════════════════════════════════════════════════════════════════════
elif page == "Resume Preview":
    st.header("Generated Resume")

    if st.session_state.generated_resume is None:
        st.info("No resume generated yet. Go to **Job Matches** and click **Generate Resume** on a job.")
    else:
        st.success("Your tailored resume is ready!")
        st.download_button(
            "⬇️ Download Resume PDF",
            data=st.session_state.generated_resume,
            file_name="tailored_resume.pdf",
            mime="application/pdf",
            type="primary",
        )
        st.caption("The resume was tailored to match the skills and requirements of the selected job.")


# ═══════════════════════════════════════════════════════════════════════════
# PAGE 4: Market Analytics
# ═══════════════════════════════════════════════════════════════════════════
elif page == "Market Analytics":
    st.header("Job Market Analytics")
    st.caption("Aggregate insights from the full job dataset.")

    try:
        resp = httpx.get(f"{API_BASE}/analytics", timeout=15)
        if resp.status_code != 200:
            st.error("Could not load analytics")
            st.stop()
        data = resp.json()
    except Exception as e:
        st.error(f"Could not reach API: {e}")
        st.stop()

    col1, col2, col3 = st.columns(3)
    col1.metric("Total Jobs Indexed", f"{data['total_jobs']:,}")
    remote = data["remote_vs_onsite"].get("remote", 0)
    onsite = data["remote_vs_onsite"].get("onsite", 0)
    col2.metric("Remote Jobs", f"{remote:,}")
    col3.metric("On-site Jobs", f"{onsite:,}")

    st.divider()

    col_skills, col_salary = st.columns(2)

    with col_skills:
        st.subheader("Top In-Demand Skills")
        if data.get("top_skills"):
            import pandas as pd
            skills_df = pd.DataFrame(data["top_skills"])
            st.bar_chart(skills_df.set_index("skill")["count"])

    with col_salary:
        st.subheader("Salary Distribution")
        if data.get("salary_distribution"):
            import pandas as pd
            sal_df = pd.DataFrame(data["salary_distribution"])
            st.bar_chart(sal_df.set_index("range")["count"])

    st.subheader("Jobs by Location (Top 15)")
    if data.get("jobs_by_location"):
        import pandas as pd
        loc_df = pd.DataFrame(data["jobs_by_location"])
        st.bar_chart(loc_df.set_index("location")["count"])
