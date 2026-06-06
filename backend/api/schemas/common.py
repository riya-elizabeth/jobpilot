from pydantic import BaseModel, Field


class UserProfile(BaseModel):
    name: str = ""
    current_title: str = ""
    skills: list[str] = Field(default_factory=list)
    years_experience: int = 0
    education: str = ""
    experience: str = ""
    publications: str = ""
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
    exclude_job_types: list[str] = Field(default_factory=list)
