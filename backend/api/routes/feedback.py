"""Feedback endpoint — triggers Q-Learning weight update."""
import logging
from fastapi import APIRouter
from api.schemas.common import UserProfile
from api.schemas.feedback import FeedbackRequest, FeedbackResponse
from learning.qlearning import process_feedback
from learning.feedback_store import get_feedback_count, load_weights, derive_profile_id

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/feedback", response_model=FeedbackResponse)
async def submit_feedback(request: FeedbackRequest):
    profile = request.profile.model_dump()
    updated_weights = process_feedback(request.job, profile, request.action, request.reject_reason)
    count = get_feedback_count()
    return FeedbackResponse(updated_weights=updated_weights, feedback_count=count)


@router.post("/weights")
async def get_profile_weights(profile: UserProfile):
    """Return the current learned weights for a given profile."""
    pid = derive_profile_id(profile.model_dump())
    return {"weights": load_weights(pid), "profile_id": pid}
