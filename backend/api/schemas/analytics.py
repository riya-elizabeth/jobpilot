from pydantic import BaseModel


class AnalyticsResponse(BaseModel):
    total_jobs: int
    top_skills: list[dict]
    salary_distribution: list[dict]
    jobs_by_location: list[dict]
    remote_vs_onsite: dict
    avg_salary: float = 0.0
