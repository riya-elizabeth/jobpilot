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

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY", ""))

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

    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )
    content = response.content[0].text.strip()
    content = re.sub(r"^```[a-z]*\n?", "", content)
    content = re.sub(r"\n?```$", "", content)
    return json.loads(content)


def render_resume_pdf(resume_data: dict) -> bytes:
    """Render structured resume JSON to a clean PDF using reportlab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )

    styles = getSampleStyleSheet()
    name_style = ParagraphStyle("Name", parent=styles["Title"], fontSize=16, spaceAfter=2, alignment=TA_CENTER)
    contact_style = ParagraphStyle("Contact", parent=styles["Normal"], fontSize=9, spaceAfter=6, alignment=TA_CENTER, textColor=colors.grey)
    section_style = ParagraphStyle("Section", parent=styles["Heading2"], fontSize=11, spaceBefore=10, spaceAfter=2, textColor=colors.HexColor("#1a1a2e"))
    body_style = ParagraphStyle("Body", parent=styles["Normal"], fontSize=9.5, spaceAfter=2)
    bullet_style = ParagraphStyle("Bullet", parent=styles["Normal"], fontSize=9.5, leftIndent=15, spaceAfter=2)
    job_title_style = ParagraphStyle("JobTitle", parent=styles["Normal"], fontSize=10, spaceBefore=6, spaceAfter=1)

    story = []

    # Header
    name = resume_data.get("contact_header", "").split("|")[0].strip()
    story.append(Paragraph(name, name_style))
    story.append(Paragraph(resume_data.get("contact_header", ""), contact_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#1a1a2e")))

    # Summary
    if resume_data.get("summary"):
        story.append(Paragraph("PROFESSIONAL SUMMARY", section_style))
        story.append(Paragraph(resume_data["summary"], body_style))

    # Skills
    if resume_data.get("skills"):
        story.append(Paragraph("SKILLS", section_style))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.lightgrey))
        skills_text = " · ".join(resume_data["skills"])
        story.append(Paragraph(skills_text, body_style))

    # Experience
    if resume_data.get("experience"):
        story.append(Paragraph("EXPERIENCE", section_style))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.lightgrey))
        for exp in resume_data["experience"]:
            story.append(Paragraph(
                f"<b>{exp.get('title', '')}</b> — {exp.get('company', '')}  <i>{exp.get('dates', '')}</i>",
                job_title_style,
            ))
            for bullet in exp.get("bullets", []):
                story.append(Paragraph(f"• {bullet}", bullet_style))

    # Education
    if resume_data.get("education"):
        story.append(Paragraph("EDUCATION", section_style))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.lightgrey))
        story.append(Paragraph(resume_data["education"], body_style))

    doc.build(story)
    return buffer.getvalue()


def generate_resume(profile: dict, job: dict, matched_skills: list[str]) -> bytes:
    """End-to-end: generate tailored resume → return PDF bytes."""
    resume_data = generate_resume_json(profile, job, matched_skills)
    return render_resume_pdf(resume_data)
