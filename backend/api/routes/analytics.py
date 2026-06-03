"""Analytics endpoint."""
from fastapi import APIRouter, Request
from analytics.market import compute_analytics, load_snapshot
from api.schemas.analytics import AnalyticsResponse

router = APIRouter()


@router.get("/analytics", response_model=AnalyticsResponse)
async def get_analytics(request: Request):
    cache = request.app.state.analytics_cache
    if not cache:
        df = load_snapshot()
        cache.update(compute_analytics(df))
    return AnalyticsResponse(**cache)
