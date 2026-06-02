"""Pydantic request/response models for FastAPI endpoints."""
from typing import Optional
from pydantic import BaseModel, Field


class UserProfile(BaseModel):
    name: str = ""
    current_title: str = ""
    skills: list[str] = Field(default_factory=list)
    years_experience: int = 0
    education: str = ""
    target_roles: list[str] = Field(default_factory=list)
    summary: str = ""
    # Search preferences
    salary_min: float = 0
    locations: list[str] = Field(default_factory=list)
    preferred_industries: list[str] = Field(default_factory=list)
    excluded_industries: list[str] = Field(default_factory=list)
    min_company_size: int = 0
    needs_visa: bool = False
    exclude_senior: bool = False
    exclude_junior: bool = False
    require_full_time: bool = False
    max_experience_years: int = 10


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


class SearchRequest(BaseModel):
    profile: UserProfile
    top_n: int = 20


class SearchResponse(BaseModel):
    jobs: list[JobResult]
    total_candidates: int
    weights_used: dict


class FeedbackRequest(BaseModel):
    job: dict
    profile: UserProfile
    action: str  # "accept" | "reject" | "skip"


class FeedbackResponse(BaseModel):
    updated_weights: dict
    feedback_count: int


class ResumeRequest(BaseModel):
    profile: UserProfile
    job: dict
    matched_skills: list[str]
    original_resume_text: Optional[str] = None  # raw text from uploaded PDF


class AnalyticsResponse(BaseModel):
    total_jobs: int
    top_skills: list[dict]
    salary_distribution: list[dict]
    jobs_by_location: list[dict]
    remote_vs_onsite: dict
