"""Resume generation and parsing endpoints."""
import base64
import logging
from fastapi import APIRouter, HTTPException, UploadFile, File
from api.schemas.resume import ResumeRequest

logger = logging.getLogger(__name__)
router = APIRouter()
parse_router = APIRouter()


@router.post("/generate-resume")
async def generate_resume(request: ResumeRequest):
    """
    Returns JSON: { pdf_b64: str, resume_data: dict }
    pdf_b64 is the PDF base64-encoded so the frontend can decode and download.
    resume_data is the structured resume dict for in-app preview.
    """
    try:
        from resume.generator import generate_resume_from_original, generate_resume_json, render_resume_pdf

        changes = {}
        if request.original_resume_text:
            pdf_bytes, resume_data, changes = generate_resume_from_original(
                original_resume_text=request.original_resume_text,
                job=request.job,
                matched_skills=request.matched_skills,
                profile_publications=request.profile.publications,
            )
        else:
            resume_data = generate_resume_json(
                profile=request.profile.model_dump(),
                job=request.job,
                matched_skills=request.matched_skills,
            )
            pdf_bytes = render_resume_pdf(resume_data)

        return {
            "pdf_b64": base64.b64encode(pdf_bytes).decode("utf-8"),
            "resume_data": resume_data,
            "changes": changes,
        }
    except Exception as e:
        logger.error(f"Resume generation failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/rebuild-resume-pdf")
async def rebuild_resume_pdf(resume_data: dict):
    """Regenerate PDF from an edited resume_data dict. Used by the frontend edit flow."""
    try:
        from resume.generator import render_resume_pdf
        pdf_bytes = render_resume_pdf(resume_data)
        return {"pdf_b64": base64.b64encode(pdf_bytes).decode("utf-8")}
    except Exception as e:
        logger.error(f"PDF rebuild failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@parse_router.post("/parse-resume")
async def parse_resume_endpoint(file: UploadFile = File(...)):
    from resume.parser import parse_resume
    pdf_bytes = await file.read()
    return parse_resume(pdf_bytes)
