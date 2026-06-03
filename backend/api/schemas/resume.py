from typing import Optional
from pydantic import BaseModel
from api.schemas.common import UserProfile


class ResumeRequest(BaseModel):
    profile: UserProfile
    job: dict
    matched_skills: list[str]
    original_resume_text: Optional[str] = None  # raw text from uploaded PDF
