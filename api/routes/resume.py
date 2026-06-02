"""Resume generation endpoint."""
import logging
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from api.models import ResumeRequest

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/generate-resume")
async def generate_resume(request: ResumeRequest):
    try:
        from resume.generator import generate_resume as gen
        pdf_bytes = gen(
            profile=request.profile.model_dump(),
            job=request.job,
            matched_skills=request.matched_skills,
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=tailored_resume.pdf"},
        )
    except Exception as e:
        logger.error(f"Resume generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))
