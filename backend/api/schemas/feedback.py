from pydantic import BaseModel
from api.schemas.common import UserProfile


class FeedbackRequest(BaseModel):
    job: dict
    profile: UserProfile
    action: str  # "accept" | "reject" | "skip"


class FeedbackResponse(BaseModel):
    updated_weights: dict
    feedback_count: int
