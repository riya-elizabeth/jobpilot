"""
Tailored resume generator.
Pipeline decides WHAT to highlight; Claude writes the language.
Flow: user profile + job + matched_skills → Claude API → JSON → reportlab PDF.
"""
import io
import json
import logging
import os
import re

import anthropic
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from reportlab.lib.enums import TA_LEFT, TA_CENTER

logger = logging.getLogger(__name__)

def _get_client():
    return anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY", ""))

RESUME_PROMPT = """You are a professional resume writer. Create a tailored resume for this candidate targeting the specific job below.

CANDIDATE PROFILE:
Name: {name}
Current Title: {current_title}
Years Experience: {years_experience}
Education: {education}
Work Experience (verbatim — use as ground truth, do NOT invent beyond this):
{experience}
Publications (verbatim — include as-is if non-empty):
{publications}
All Skills: {all_skills}
Skills that match THIS job: {matched_skills}
Professional Summary: {summary}

TARGET JOB:
Title: {job_title}
Company: {company}
Description (first 500 chars): {job_description}

INSTRUCTIONS:
- Lead with skills that match this specific job: {matched_skills}
- If 'Work Experience' is non-empty, populate the experience array using ONLY those roles/companies/dates (rewrite bullets to target the job, but do not add companies or titles that aren't listed)
- If 'Work Experience' is empty, leave the experience array empty — do NOT fabricate roles or companies
- If 'Publications' is non-empty, include it verbatim in the publications field; otherwise omit (empty string)
- Do NOT invent experience, certifications, or companies
- Keep it concise — 1 page max
- If candidate is a student/new grad, lead with education

Return ONLY valid JSON (no markdown):
{{
  "contact_header": "{name} | LinkedIn: [candidate adds] | Email: [candidate adds]",
  "summary": "3-4 sentence tailored professional summary targeting {job_title}",
  "skills": ["skill1", "skill2", ...],
  "experience": [
    {{
      "title": "Job Title",
      "company": "Company",
      "dates": "YYYY – YYYY",
      "bullets": ["bullet 1", "bullet 2", "bullet 3"]
    }}
  ],
  "education": "Degree, Institution, Year",
  "publications": "verbatim from candidate's publications list, or empty string"
}}"""


def generate_resume_json(profile: dict, job: dict, matched_skills: list[str]) -> dict:
    """Call Claude to generate tailored resume content as structured JSON."""
    prompt = RESUME_PROMPT.format(
        name=profile.get("name", "Candidate"),
        current_title=profile.get("current_title", ""),
        years_experience=profile.get("years_experience", 0),
        education=profile.get("education", ""),
        experience=profile.get("experience", ""),
        publications=profile.get("publications", ""),
        all_skills=", ".join(profile.get("skills", [])),
        matched_skills=", ".join(matched_skills) if matched_skills else "General skills",
        summary=profile.get("summary", ""),
        job_title=job.get("title", ""),
        company=job.get("company", ""),
        job_description=str(job.get("description", ""))[:500],
    )

    response = _get_client().messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )
    content = response.content[0].text.strip()
    start = content.find("{")
    end = content.rfind("}") + 1
    if start == -1 or end == 0:
        raise ValueError("No JSON object in Claude response for resume generation")
    data = json.loads(content[start:end])
    # Normalise publications: Claude may return null, a list, or a string
    pubs = data.get("publications") or ""
    if isinstance(pubs, list):
        pubs = "\n".join(str(p) for p in pubs)
    data["publications"] = str(pubs)
    return data


def render_resume_pdf(resume_data: dict) -> bytes:
    """Render structured resume JSON to a clean multi-page PDF using reportlab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        allowSplitting=1,
    )

    styles = getSampleStyleSheet()
    name_style = ParagraphStyle(
        "Name", parent=styles["Title"],
        fontSize=15, spaceAfter=2, alignment=TA_CENTER, leading=18,
    )
    contact_style = ParagraphStyle(
        "Contact", parent=styles["Normal"],
        fontSize=8.5, spaceAfter=5, alignment=TA_CENTER,
        textColor=colors.HexColor("#475569"), leading=12,
    )
    section_style = ParagraphStyle(
        "Section", parent=styles["Normal"],
        fontSize=9.5, spaceBefore=8, spaceAfter=2,
        textColor=colors.HexColor("#1d4ed8"), fontName="Helvetica-Bold",
        leading=12,
    )
    body_style = ParagraphStyle(
        "Body", parent=styles["Normal"],
        fontSize=9, spaceAfter=3, leading=13, wordWrap="LTR",
    )
    bullet_style = ParagraphStyle(
        "Bullet", parent=styles["Normal"],
        fontSize=9, leftIndent=12, spaceAfter=2, leading=13, wordWrap="LTR",
    )
    job_title_style = ParagraphStyle(
        "JobTitle", parent=styles["Normal"],
        fontSize=9.5, spaceBefore=5, spaceAfter=1,
        fontName="Helvetica-Bold", leading=13,
    )
    job_sub_style = ParagraphStyle(
        "JobSub", parent=styles["Normal"],
        fontSize=8.5, spaceAfter=1, textColor=colors.HexColor("#475569"), leading=12,
    )

    story = []

    # Header
    name = resume_data.get("contact_header", "").split("|")[0].strip()
    contact_rest = " | ".join(
        p.strip() for p in resume_data.get("contact_header", "").split("|")[1:]
    )
    story.append(Paragraph(name, name_style))
    if contact_rest:
        story.append(Paragraph(contact_rest, contact_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#0f172a"), spaceAfter=4))

    # Summary
    if resume_data.get("summary"):
        story.append(Paragraph("PROFESSIONAL SUMMARY", section_style))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#bfdbfe"), spaceAfter=3))
        story.append(Paragraph(resume_data["summary"], body_style))

    # Skills — wrap long lists across lines naturally
    if resume_data.get("skills"):
        story.append(Paragraph("SKILLS", section_style))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#bfdbfe"), spaceAfter=3))
        # Group skills into rows of ~8 to prevent horizontal overflow
        skills = resume_data["skills"]
        chunk = 8
        for i in range(0, len(skills), chunk):
            story.append(Paragraph(" · ".join(skills[i:i+chunk]), body_style))

    # Experience
    if resume_data.get("experience"):
        story.append(Paragraph("EXPERIENCE", section_style))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#bfdbfe"), spaceAfter=3))
        for exp in resume_data["experience"]:
            story.append(Paragraph(exp.get("title", ""), job_title_style))
            story.append(Paragraph(
                f"{exp.get('company', '')}  ·  {exp.get('dates', '')}",
                job_sub_style,
            ))
            for bullet in exp.get("bullets", []):
                # Escape any XML special chars in bullet text
                safe_bullet = bullet.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                story.append(Paragraph(f"• {safe_bullet}", bullet_style))

    # Education
    if resume_data.get("education"):
        story.append(Paragraph("EDUCATION", section_style))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#bfdbfe"), spaceAfter=3))
        story.append(Paragraph(resume_data["education"], body_style))

    # Publications (optional)
    pubs_raw = resume_data.get("publications") or ""
    if isinstance(pubs_raw, list):
        pubs_raw = "\n".join(str(p) for p in pubs_raw)
    pubs_raw = str(pubs_raw).strip()
    if pubs_raw:
        story.append(Paragraph("PUBLICATIONS", section_style))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#bfdbfe"), spaceAfter=3))
        for line in pubs_raw.splitlines():
            line = line.strip()
            if line:
                safe_line = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                story.append(Paragraph(f"• {safe_line}", bullet_style))

    doc.build(story)
    return buffer.getvalue()


def generate_resume(profile: dict, job: dict, matched_skills: list[str]) -> bytes:
    """End-to-end: generate tailored resume → return PDF bytes."""
    resume_data = generate_resume_json(profile, job, matched_skills)
    return render_resume_pdf(resume_data)


TAILORED_SYSTEM = (
    "You are an expert resume writer. The user has provided their original resume and a job description. "
    "Your task is to rewrite the resume so it is tailored to this specific role. Rules:\n"
    "- Keep the EXACT same section structure as the original (same headers, same order)\n"
    "- Only change the content — rephrase bullet points and adjust the summary to match the JD\n"
    "- Do not invent experience, qualifications, or skills the candidate does not have\n"
    "- Emphasise skills and experiences from the original resume most relevant to this JD\n"
    "- Keep contact information, job titles, company names, dates, and education VERBATIM\n"
    "- Do not remove any jobs from the original resume"
)

TAILORED_USER_PROMPT = """Here is the candidate's original resume:

<original_resume>
{original_resume_text}
</original_resume>

Here is the job to tailor the resume for:

<job>
Title: {job_title}
Company: {company}
Description: {job_description}
</job>

Prioritise these matching skills: {matched_skills}

Return ONLY valid JSON — no markdown, no explanation:
{{
  "contact_header": "VERBATIM name and contact line from original",
  "summary": "3-4 sentence tailored professional summary",
  "skills": ["most relevant skills first", "then remaining skills from original"],
  "experience": [
    {{
      "title": "VERBATIM job title from original",
      "company": "VERBATIM company name from original",
      "dates": "VERBATIM date range from original",
      "bullets": ["rewritten bullet emphasising JD relevance", "another bullet"]
    }}
  ],
  "education": "VERBATIM education line from original",
  "publications": "VERBATIM publications section from original, or empty string if none"
}}"""


def _compute_changes(new_data: dict, original_text: str) -> dict:
    """
    Return per-field boolean markers: True = this field was rewritten vs original.
    Used by the frontend diff preview to highlight changed content.
    """
    orig = original_text.lower()

    def _is_new(text: str) -> bool:
        if not text or not orig:
            return False
        t = text.lower()
        if t in orig:
            return False
        # Check for any 5-word phrase overlap
        words = t.split()
        for i in range(max(1, len(words) - 4)):
            phrase = " ".join(words[i:i+5])
            if len(phrase) > 15 and phrase in orig:
                return False
        return True

    return {
        "summary": _is_new(new_data.get("summary", "")),
        "experience": [
            [_is_new(b) for b in exp.get("bullets", [])]
            for exp in new_data.get("experience", [])
        ],
    }


def generate_resume_from_original(
    original_resume_text: str,
    job: dict,
    matched_skills: list[str],
    profile_publications: str = "",
) -> tuple[bytes, dict, dict]:
    """
    Rewrite the candidate's original resume tailored to a specific job.
    Returns (pdf_bytes, resume_data, changes) where changes marks rewritten fields.
    """
    user_msg = TAILORED_USER_PROMPT.format(
        original_resume_text=original_resume_text[:4000],
        job_title=job.get("title", ""),
        company=job.get("company", ""),
        job_description=str(job.get("description", "")),  # full description, no truncation
        matched_skills=", ".join(matched_skills) if matched_skills else "general skills",
    )

    response = _get_client().messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=2048,
        system=TAILORED_SYSTEM,
        messages=[{"role": "user", "content": user_msg}],
    )
    content = response.content[0].text.strip()
    start = content.find("{")
    end = content.rfind("}") + 1
    if start == -1 or end == 0:
        raise ValueError("No JSON object in Claude response for resume rewrite")
    resume_data = json.loads(content[start:end])
    # Normalise publications in case Claude returns null or a list
    pubs = resume_data.get("publications") or ""
    if isinstance(pubs, list):
        pubs = "\n".join(str(p) for p in pubs)
    pubs = str(pubs).strip()
    # Prefer manually-entered profile publications over what Claude extracted
    if profile_publications and profile_publications.strip():
        pubs = profile_publications.strip()
    resume_data["publications"] = pubs
    changes = _compute_changes(resume_data, original_resume_text)
    pdf_bytes = render_resume_pdf(resume_data)
    return pdf_bytes, resume_data, changes
