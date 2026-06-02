# JobPilot — Feature Upgrades

---

## 1. Bug Fix — Resume Pre-fill

After PDF parsing, extracted fields are not being pre-filled into the profile form. Fix this:

- Store all extracted fields in `st.session_state` with keys: `extracted_name`, `extracted_title`, `extracted_years`, `extracted_education`, `extracted_skills`
- Use these as the `value=` parameter for each corresponding input field
- Fields must remain editable — user can override anything after pre-fill

---

## 2. Skills — Searchable Dropdown with Manual Add

Replace the plain text skills input with a two-part component:

**Predefined multiselect** using `st.multiselect` with at least these options:
Python, R, SQL, Java, Scala, C++, JavaScript, TypeScript, Go, Machine Learning, Deep Learning, NLP, Computer Vision, PyTorch, TensorFlow, scikit-learn, Keras, XGBoost, LightGBM, pandas, NumPy, Spark, PySpark, Kafka, Airflow, dbt, Databricks, PostgreSQL, MySQL, MongoDB, Redis, BigQuery, Snowflake, AWS, GCP, Azure, Docker, Kubernetes, Terraform, CI/CD, Tableau, Power BI, Looker, Excel, Statistics, A/B Testing, Causal Inference, Bayesian Methods, Data Engineering, MLOps, Feature Engineering, Model Deployment, Communication, Leadership, Project Management, Agile, Product Sense

**Manual add** below the multiselect: a `st.text_input` labeled "Add a custom skill" with an Add button. Clicking it appends the value to the selected skills list and persists it in `st.session_state`.

**Chip display**: render all selected skills (predefined + custom) as a visual chip row using `st.markdown` with inline HTML badges.

---

## 3. Tailored Resume Generation

When the user clicks "Resume" on a job card:

1. Take the user's original uploaded resume (raw PDF bytes from `st.session_state`)
2. Take the full job description text of the selected role
3. Send both to the LLM with this system prompt:

> "You are an expert resume writer. The user has provided their original resume and a job description. Your task is to rewrite the resume so it is tailored to this specific role. Rules:
> - Keep the EXACT same section structure and formatting as the original (same headers, same order of sections, same layout style)
> - Only change the content — rephrase bullet points, reorder experiences, and adjust the summary to match the JD requirements
> - Do not invent experience, qualifications, or skills the candidate does not have
> - Emphasise skills and experiences from the original resume that are most relevant to this JD
> - Keep the same contact information exactly
> - Output the full rewritten resume text, preserving all original formatting markers"

4. Generate the tailored resume as a downloadable PDF that visually matches the original resume's layout as closely as possible

---

## 4. Multiple Accepted Roles → Multiple Resumes

- Store each accepted job in `st.session_state["accepted_jobs"]` as a list of dicts: `{title, company, location, salary, description, url, match_score}`
- On the Resume Preview page, iterate over `accepted_jobs` and render one resume block per role, stacked vertically
- Each block shows the job title + company as a header, the tailored resume content, then a download button
- Label each download: `"Download resume — [Job Title] at [Company].pdf"`

---

## 5. Accept State on Job Cards

When a job card is accepted:

- Set `st.session_state[f"job_accepted_{job_id}"]= True` using a stable `job_id` (e.g. hash of title + company)
- Re-render the card with a green "✓ Accepted" badge replacing the Accept / Reject / Skip buttons
- Remove all three action buttons once accepted — none should be clickable again
- Apply a subtle green left border accent to the accepted card

---

## 6. Accepted Jobs Page

Add a new sidebar navigation item **"Accepted Jobs"** between Job Matches and Resume Preview. On this page show:

- Company initials avatar (2-letter circle)
- Job title, company, location, salary, match score, date/time accepted
- A "View JD" expander with the full job description
- A "Generate Resume" button that navigates to Resume Preview and triggers generation for that role
- Empty state message if no jobs have been accepted yet

---

## 7. My Resumes Page

Add a new sidebar navigation item **"My Resumes"** after Accepted Jobs. Each generated resume shows as a card with:

- Job title and company it was tailored for
- Date generated
- Preview button (see section 8)
- Download PDF button
- Regenerate button that re-runs tailoring with the same JD

Show an empty state if no resumes have been generated yet.

---

## 8. Resume Preview Before Download

Before any resume PDF is downloaded, show a full preview:

- Render the tailored resume text in a styled container (white background card, name in large bold, section headers with a bottom border, bullet points for experience)
- Place the Download PDF button **below** the preview
- Include an `st.text_area` pre-filled with the resume text so the user can make final edits before downloading

---

## General Requirements

- Persist all state in `st.session_state` — nothing should reset on page interaction
- All new pages must follow the existing sidebar navigation pattern
- Do not break any existing functionality (job ingestion, scoring, feedback learning, CSV export, market analytics)
- Use the same LLM API client and pattern already present in the codebase for any new LLM calls
- Add clear inline comments for every new function
