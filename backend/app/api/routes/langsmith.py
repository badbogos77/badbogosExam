from fastapi import APIRouter
from pydantic import BaseModel
from app.core.langsmith_setup import get_status, toggle
from app.config import settings

router = APIRouter(prefix="/api/langsmith", tags=["langsmith"])


class ToggleRequest(BaseModel):
    enabled: bool


@router.get("/status")
async def langsmith_status():
    """LangSmith 연결 상태 및 대시보드 링크를 반환합니다."""
    status = get_status()
    return {
        "enabled":       status.get("enabled", False),
        "project":       status.get("project") or settings.langsmith_project,
        "endpoint":      status.get("endpoint") or settings.langchain_endpoint,
        "dashboard_url": status.get("dashboard_url"),
        "reason":        status.get("reason"),
        "api_key_set":   bool(settings.langsmith_api_key),
    }


@router.post("/toggle")
async def toggle_langsmith(req: ToggleRequest):
    """런타임에서 LangSmith 트레이싱을 켜거나 끕니다."""
    result = toggle(req.enabled)
    return result
