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
All Skills: {all_skills}
Skills that match THIS job: {matched_skills}
Professional Summary: {summary}

TARGET JOB:
Title: {job_title}
Company: {company}
Description (first 500 chars): {job_description}

INSTRUCTIONS:
- Lead with skills that match this specific job: {matched_skills}
- Rewrite experience bullets to emphasize relevance to this role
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
  "education": "Degree, Institution, Year"
}}"""


def generate_resume_json(profile: dict, job: dict, matched_skills: list[str]) -> dict:
    """Call Claude to generate tailored resume content as structured JSON."""
    prompt = RESUME_PROMPT.format(
        name=profile.get("name", "Candidate"),
        current_title=profile.get("current_title", ""),
        years_experience=profile.get("years_experience", 0),
        education=profile.get("education", ""),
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
    return json.loads(content[start:end])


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

    doc.build(story)
    return buffer.getvalue()


def generate_resume(profile: dict, job: dict, matched_skills: list[str]) -> bytes:
    """End-to-end: generate tailored resume → return PDF bytes."""
    resume_data = generate_resume_json(profile, job, matched_skills)
    return render_resume_pdf(resume_data)


REWRITE_PROMPT = """You are an expert resume writer. Rewrite the candidate's resume to target the specific job below.

STRICT RULES — follow exactly:
1. Copy the candidate's name and contact info VERBATIM into contact_header
2. Copy every job title, company name, and date range VERBATIM — do NOT change any of these
3. Copy the education line VERBATIM
4. Only rewrite: the summary, bullet points (keep same count per role), and skills list
5. Do NOT add jobs, companies, degrees, or dates that are not in the original resume
6. Do NOT remove any jobs from the original resume
7. Rewrite bullet points to emphasise relevance to the target job — use action verbs and quantify where possible
8. Move the most relevant skills to the front of the skills list: {matched_skills}

ORIGINAL RESUME TEXT (extract all jobs, companies, dates, and contact info from here):
{original_resume_text}

TARGET JOB:
Title: {job_title}
Company: {company}
Job Description: {job_description}

Return ONLY a valid JSON object — no markdown, no explanation, nothing else:
{{
  "contact_header": "VERBATIM name and contact line from original",
  "summary": "3-4 sentence summary tailored to {job_title} role",
  "skills": ["most relevant skills first", "then others from original"],
  "experience": [
    {{
      "title": "VERBATIM job title from original",
      "company": "VERBATIM company name from original",
      "dates": "VERBATIM date range from original",
      "bullets": ["rewritten bullet emphasising relevance", "another bullet", "another"]
    }}
  ],
  "education": "VERBATIM education line from original"
}}"""


def generate_resume_from_original(
    original_resume_text: str,
    job: dict,
    matched_skills: list[str],
) -> tuple[bytes, dict]:
    """
    Rewrite the candidate's original resume tailored to a specific job.
    Preserves real experience/dates/companies — only rewrites language and emphasis.
    Returns (pdf_bytes, resume_data_dict).
    """
    prompt = REWRITE_PROMPT.format(
        matched_skills=", ".join(matched_skills) if matched_skills else "general skills",
        original_resume_text=original_resume_text[:4000],  # stay within token budget
        job_title=job.get("title", ""),
        company=job.get("company", ""),
        job_description=str(job.get("description", ""))[:800],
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
        raise ValueError("No JSON object in Claude response for resume rewrite")
    resume_data = json.loads(content[start:end])
    pdf_bytes = render_resume_pdf(resume_data)
    return pdf_bytes, resume_data
