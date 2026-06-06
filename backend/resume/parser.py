"""
Resume PDF parser.
Flow: PDF upload → pdfplumber text extraction → Claude API → structured profile dict.
"""

import json
import logging
import os
import re

import anthropic
import pdfplumber

logger = logging.getLogger(__name__)


def _get_client():
    return anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY", ""))


PARSE_PROMPT = """You are a resume parser. Extract structured information from the resume text below.

Return ONLY valid JSON with exactly these fields (no markdown, no explanation):
{{
  "name": "full name or empty string",
  "current_title": "most recent job title or empty string",
  "skills": ["skill1", "skill2"],
  "years_experience": 0,
  "education": "highest degree and institution or empty string",
  "experience": "full work history as multi-line string: each role on its own line with title, company, dates, and key bullets",
  "publications": "list of publications, papers, or research as a multi-line string, or empty string if none",
  "target_roles": ["role1", "role2"],
  "summary": "2-3 sentence professional summary"
}}

Rules:
- skills: include ALL technical skills (languages, frameworks, tools, platforms, certifications)
- years_experience: integer, total professional years (0 for students/recent grads)
- experience: copy the candidate's work history section verbatim (or reconstruct from the text); preserve titles, companies, dates, and bullet points as a single string
- publications: extract any publications, papers, patents, or research listed; empty string if none present
- target_roles: infer 2-3 likely target roles from background if not stated
- Return valid JSON only — no markdown fences, no extra text

Resume text:
{resume_text}"""


def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Extract raw text from PDF bytes using pdfplumber."""
    import io

    text_parts = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                text_parts.append(text)
    return "\n".join(text_parts)


def parse_resume(pdf_bytes: bytes) -> dict:
    """
    Parse a resume PDF into a structured profile dict.
    Also returns raw_text (full extracted text) for downstream use by resume tailoring.
    Uses LLM for robustness across varied resume formats.
    """
    raw_text = extract_text_from_pdf(pdf_bytes)
    if not raw_text.strip():
        logger.warning("PDF text extraction returned empty content")
        profile = _empty_profile()
        profile["raw_text"] = ""
        return profile

    # Truncate to ~3000 chars for Claude parse prompt only; raw_text is stored full
    truncated = raw_text[::]

    try:
        response = _get_client().messages.create(
            # TODO: adjust model and max_tokens as needed based on prompt length and response size
            model="claude-haiku-4-5-20251001",  # fast + cheap for parsing
            max_tokens=5000,
            messages=[
                {
                    "role": "user",
                    "content": PARSE_PROMPT.format(resume_text=truncated),
                }
            ],
        )
        content = response.content[0].text.strip()
        # Extract JSON block robustly — handles markdown fences and trailing text
        start = content.find("{")
        end = content.rfind("}") + 1
        if start == -1 or end == 0:
            logger.error("No JSON object found in Claude response")
            profile = _empty_profile()
            profile["raw_text"] = raw_text
            return profile
        content = content[start:end]
        profile = json.loads(content)
        # Ensure list fields are lists
        profile["skills"] = list(profile.get("skills") or [])
        profile["target_roles"] = list(profile.get("target_roles") or [])
        profile["years_experience"] = int(profile.get("years_experience") or 0)
        profile["experience"] = str(profile.get("experience") or "")
        profile["publications"] = str(profile.get("publications") or "")
        profile["raw_text"] = raw_text  # full text for resume tailoring
        logger.info(
            f"Parsed resume: {len(profile['skills'])} skills, {profile['years_experience']}yr exp"
        )
        return profile
    except Exception as e:
        logger.error(f"Resume parsing failed: {e}")
        profile = _empty_profile()
        profile["raw_text"] = raw_text
        return profile


def _empty_profile() -> dict:
    return {
        "name": "",
        "current_title": "",
        "skills": [],
        "years_experience": 0,
        "education": "",
        "experience": "",
        "publications": "",
        "target_roles": [],
        "summary": "",
    }
