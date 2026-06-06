from pydantic import BaseModel
from api.schemas.common import UserProfile


class FeedbackRequest(BaseModel):
    job: dict
    profile: UserProfile
    action: str  # "accept" | "reject" | "skip"
    reject_reason: str | None = None  # "location" | "salary" | "skills" | "role_fit" | "industry" | "experience"


class FeedbackResponse(BaseModel):
    updated_weights: dict
    feedback_count: int
