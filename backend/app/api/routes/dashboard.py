from fastapi import APIRouter
from app.services.stats_service import StatsService

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats")
async def get_stats():
    svc = StatsService()
    return svc.get_stats()


@router.get("/progress")
async def get_progress():
    svc = StatsService()
    return svc.get_progress()
