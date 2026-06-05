from typing import Optional
from pydantic import BaseModel, Field
from api.schemas.common import UserProfile


class RefreshRequest(BaseModel):
    target_roles: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)


class JobResult(BaseModel):
    job_id: str
    title: str
    company: str
    location: str
    salary_min: float
    salary_max: float
    skills: str
    job_type: str
    remote: bool
    url: str
    score: float
    score_breakdown: dict
    matched_skills: list[str]
    explanation: str
    flag: Optional[str] = None
    description: str = ""
    # CHANGE: posted_date for display and time filtering
    posted_date: str = ""


class SearchRequest(BaseModel):
    profile: UserProfile
    top_n: int = 20


class SearchResponse(BaseModel):
    jobs: list[JobResult]
    total_candidates: int
    weights_used: dict
