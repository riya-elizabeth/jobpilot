"""Feedback endpoint — triggers Q-Learning weight update."""
import logging
from fastapi import APIRouter
from api.schemas.feedback import FeedbackRequest, FeedbackResponse
from learning.qlearning import process_feedback
from learning.feedback_store import get_feedback_count

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/feedback", response_model=FeedbackResponse)
async def submit_feedback(request: FeedbackRequest):
    profile = request.profile.model_dump()
    updated_weights = process_feedback(request.job, profile, request.action)
    count = get_feedback_count()
    return FeedbackResponse(updated_weights=updated_weights, feedback_count=count)
