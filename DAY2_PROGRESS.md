# JobPilot — Day 2 Progress & Changes
**Date:** June 2, 2026

---

## Summary

Day 2 focused entirely on fixing bugs discovered during live testing and implementing the 8 UI upgrades from `jobpilot_upgrades.md`. No new pipeline components were added — all work was on making the existing system work correctly and look professional.

---

## Bugs Fixed

### Bug 1 — Resume Parsing Returned Empty Fields (Critical)

**Symptom:** Uploading a PDF resume returned `{name: "", skills: [], ...}` — all empty.

**Root cause 1:** `api/main.py` never called `load_dotenv()`. When uvicorn starts as a subprocess, it doesn't inherit the shell environment. The Anthropic API key was an empty string at import time, so every Claude call failed silently.

**Root cause 2:** `resume/parser.py` had this prompt:
```python
PARSE_PROMPT = """...Return JSON: { "name": "...", "skills": [...] }..."""
```
When Python's `.format(resume_text=text)` ran on this string, the `{` and `}` around the JSON example were interpreted as Python format placeholders → `KeyError: '\n  "name"'`. The exception was caught silently, returning empty fields.

**Root cause 3:** The Anthropic client was initialized at module import time (`client = anthropic.Anthropic(api_key=os.getenv(...))`). Since the API key wasn't loaded yet at import, the client had an empty key even after `load_dotenv()` was fixed.

**Fixes:**
- `api/main.py`: added `from dotenv import load_dotenv; load_dotenv()` at the very top
- `resume/parser.py`: escaped all JSON example braces as `{{` and `}}` in the prompt
- `resume/parser.py` + `resume/generator.py`: replaced module-level `client = ...` with `def _get_client(): return anthropic.Anthropic(api_key=os.getenv(...))` called at request time
- Both files: replaced fragile regex stripping with robust JSON extraction: `content[content.find("{") : content.rfind("}")+1]`

---

### Bug 2 — Resume Upload Caused Infinite Rerun Loop

**Symptom:** After uploading a PDF, the form disappeared and kept flashing.

**Root cause:** After parsing, we called `st.rerun()` to refresh the form. But on rerun, the file uploader still showed the file → `if uploaded:` was True again → parse again → `st.rerun()` again → infinite loop.

**Fix:** Track the last parsed filename in session state:
```python
if uploaded.name != st.session_state.get("parsed_resume_filename"):
    # parse, then:
    st.session_state.parsed_resume_filename = uploaded.name
    st.rerun()
```
Now it only parses once per file. Re-uploading the same file won't re-parse; uploading a different file will.

---

### Bug 3 — Non-English Jobs Appearing in Results

**Symptom:** Job matches included German-language postings ("Trainee Softwareentwickler (m/w/d) @ Campusjäger") — ~23% of the 42,504 ChromaDB jobs were from European job boards.

**Fix:** Added a new hard filter in `matching/filters.py`:
```python
NON_ENGLISH_PATTERNS = re.compile(
    r'\(m/w/d\)|\(m/f/d\)|\(w/m/d\)|GmbH\b|AG\b|Vollzeit|Teilzeit|suchen\s|für\s',
    re.IGNORECASE
)
```
Jobs matching these patterns in the title are excluded before scoring.

---

### Bug 4 — Resume PDF Cut Off (Content Missing)

**Symptom:** Generated PDFs were missing the Experience section or Education — content was getting clipped.

**Root cause:** `SimpleDocTemplate` without `allowSplitting=1` and with large font sizes caused content to overflow the single page without flowing to page 2. Long bullet text also caused horizontal overflow.

**Fix in `resume/generator.py`:**
- Set `allowSplitting=1` on the document
- Reduced font sizes: body 9.5pt → 9pt, section headers 11pt → 9.5pt
- Split skills into rows of 8 with `" · ".join(skills[i:i+8])` to prevent horizontal overflow
- Separated job title and company onto two lines (title bold, company+dates in grey subline)
- XML-escaped bullet text: `bullet.replace("&","&amp;").replace("<","&lt;")`

---

### Bug 5 — Resume Preview Not Showing

**Symptom:** Resume Preview page showed "Download to view" message instead of the styled preview.

**Root cause:** The API returned raw PDF bytes (`Response(content=pdf_bytes, media_type="application/pdf")`). The frontend stored `resume_data = {}` (empty) because the structured JSON was never returned. The preview check `if resume_data and resume_data.get("contact_header")` always failed.

**Fix:**
- `api/routes/resume.py`: changed response to JSON `{pdf_b64: base64(pdf), resume_data: dict}`
- `app/main.py` `_generate_resume_api()`: decodes `base64.b64decode(data["pdf_b64"])` for the PDF and stores `data["resume_data"]` for the preview
- All resume storage locations updated to save `resume_data` instead of `{}`

---

## Features Implemented

### Feature 1 — Skills Multiselect + Custom Add + Chip Display

Replaced the freetext skills textarea with:
1. **`st.multiselect`** with 55 predefined tech skills (Python, PyTorch, Spark, dbt, MLOps, etc.)
2. **Custom add**: text input + "Add" button → appends to `st.session_state.selected_skills`
3. **Chip display**: all selected skills rendered as blue HTML badges
4. On save, `skills = st.session_state.selected_skills` (no more comma-splitting)

---

### Feature 2 — Mandatory Field Validation with Red *

Required fields (Full Name, Target Roles, Preferred Locations, Skills) now show a red `*` label rendered via `st.markdown` with inline HTML. Clicking "Find My Best Matches" without them shows:
```
Please fill in the following required fields: Full Name, Skills (at least one)
```
and stops execution via `st.stop()`.

---

### Feature 3 — Tailored Resume from Original PDF

When a PDF is uploaded, its raw bytes are stored in `st.session_state.uploaded_pdf_bytes`. When "Generate Resume" is clicked, the frontend extracts the text with pdfplumber and sends it as `original_resume_text` in the API request.

New function `generate_resume_from_original()` in `resume/generator.py` uses a stricter rewrite prompt:
- VERBATIM rule for name, job titles, companies, dates, education
- Bullet rewriting only — no invented experience
- Matched skills moved to front of skills list
- Returns `(pdf_bytes, resume_data)` tuple

If no PDF was uploaded, falls back to profile-only generation.

---

### Feature 4 — Job Card Action States (Accept / Reject / Skip)

All three action buttons now lock after use:

| Action | Left border | Label shown | Buttons |
|---|---|---|---|
| Accept | 4px green | ✓ Accepted (green) | All hidden |
| Reject | 4px red | ✗ Rejected (red) | All hidden |
| Skip | 4px grey | ⏭ Skipped (grey) | All hidden |

State tracked in session state sets: `accepted_job_ids`, `rejected_job_ids`, `skipped_job_ids`.

---

### Feature 5 — Resume Button State

The Resume button is always visible (separate from the action buttons). Its label changes:
- Before generation: `📄 Resume`
- After first generation: `🔄 Regenerate`

Tracked via `resume_job_ids` set in session state.

---

### Feature 6 — Accepted Jobs Page (New Page)

New sidebar page showing all accepted jobs with:
- Company initials avatar (2-letter colored circle, color derived from company name)
- Job title, company, salary, match score badge, accepted timestamp
- "View Job Description" expander
- "📄 Generate Resume" / "🔄 Regenerate Resume" button

---

### Feature 7 — My Resumes Page (New Page)

Dedicated page for all generated resumes:
- Job title + company + generation timestamp
- "👁 Preview" button → sets `preview_resume_id` and prompts user to go to Resume Preview
- "⬇️ Download PDF" download button with filename `resume_[JobTitle]_[Company].pdf`
- "🔄 Regenerate" button for accepted jobs

---

### Feature 8 — Resume Preview with Highlighted Changes

Resume Preview page now renders a styled in-app preview:
- White card with name in large bold, section headers in blue with underline
- Bullets and summary compared against original resume text using 4-word phrase matching
- Any content not found in the original is highlighted **yellow** with an amber left border
- Legend at the bottom: "Highlighted sections were rewritten to match this job"
- Editable text area pre-filled with plain text version for final edits before download

---

### Navigation

Sidebar now has 6 pages in order:
```
Profile Setup → Job Matches → Accepted Jobs → My Resumes → Resume Preview → Market Analytics
```

---

## Files Changed

| File | What changed |
|---|---|
| `api/main.py` | Added `load_dotenv()` at startup |
| `api/models.py` | Added `original_resume_text: Optional[str]` to `ResumeRequest` |
| `api/routes/resume.py` | Returns `{pdf_b64, resume_data}` JSON instead of raw PDF bytes |
| `app/main.py` | All 8 features + 6-page navigation + bug fixes (700+ lines changed) |
| `matching/filters.py` | Non-English job filter (German patterns) |
| `resume/generator.py` | Lazy client, robust JSON extraction, REWRITE_PROMPT, multi-page PDF renderer |
| `resume/parser.py` | Escaped braces in prompt, lazy client, robust JSON extraction |

---

## Test Results

```
49 passed in 0.04s
```

All existing unit and persona tests pass. No regressions.

---

## Current State of the App

- **Fully working:** Resume upload → parse → pre-fill → search → ranked matches → accept/reject/skip → feedback → Q-Learning weight update → generate resume → preview → download
- **Non-English jobs:** Filtered out at query time
- **German jobs in ChromaDB:** Still there (~23% of 42k), but filtered before ranking
- **Resume quality:** Now rewrites from original PDF text with VERBATIM name/company/dates
- **Preview:** Styled HTML with yellow highlights on AI-changed sections

---

## Next Steps (Day 3)

1. **GCP Cloud Run deployment** — build Docker image, deploy, get public URL
2. **Benchmark script** — BGE vs BM25 NDCG@10, Q-Learning improvement over 10 rounds
3. **Integration tests** — full pipeline test, feedback loop test
4. **brief.pdf** — architecture diagram, technique benchmarks, persona pass/fail table
5. **prompts.md** — log of AI prompts used
