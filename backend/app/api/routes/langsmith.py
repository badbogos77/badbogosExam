"""
[학습] app/api/routes/langsmith.py — LangSmith 런타임 제어 엔드포인트

LangSmith 트레이싱을 서버 재시작 없이 켜고 끌 수 있는 API입니다.

엔드포인트:
  GET  /api/langsmith/status → 현재 LangSmith 연결 상태 조회
  POST /api/langsmith/toggle → 런타임 ON/OFF 토글

런타임 토글 동작 원리:
  langsmith_setup.py의 _runtime_enabled 전역 변수를 변경합니다.
  LLMService.get_llm()에서 is_enabled()를 호출해 현재 상태를 확인합니다.
  환경변수(LANGCHAIN_TRACING_V2)를 직접 수정해 LangChain 내부에도 반영합니다.
"""

from fastapi import APIRouter
from pydantic import BaseModel
from app.core.langsmith_setup import get_status, toggle
from app.config import settings

router = APIRouter(prefix="/api/langsmith", tags=["langsmith"])


class ToggleRequest(BaseModel):
    """LangSmith 토글 요청 스키마"""
    enabled: bool   # True: 활성화, False: 비활성화


@router.get("/status")
async def langsmith_status():
    """
    [학습] LangSmith 연결 상태를 반환합니다.

    get_status() → langsmith_setup.py의 _status 전역 딕셔너리를 반환합니다.
    _status는 init_langsmith() 또는 toggle() 호출 시 업데이트됩니다.

    api_key_set: API Key 설정 여부를 알려줍니다 (Key 값 자체는 반환하지 않음).
    dashboard_url: UUID 기반 LangSmith 대시보드 URL.
    """
    status = get_status()
    return {
        "enabled":       status.get("enabled", False),
        "project":       status.get("project") or settings.langsmith_project,
        "endpoint":      status.get("endpoint") or settings.langchain_endpoint,
        "dashboard_url": status.get("dashboard_url"),
        "reason":        status.get("reason"),
        "api_key_set":   bool(settings.langsmith_api_key),  # Key 값 대신 설정 여부만
    }


@router.post("/toggle")
async def toggle_langsmith(req: ToggleRequest):
    """
    [학습] LangSmith 트레이싱을 런타임에 켜거나 끕니다.

    toggle(enabled) 내부 동작:
      1. API Key 유무 확인 (켜려는데 Key가 없으면 실패 반환)
      2. _runtime_enabled 전역 변수 설정
      3. os.environ["LANGCHAIN_TRACING_V2"] 수정 (LangChain 내부 반영)
      4. 켤 때: LangSmith Client로 프로젝트 UUID 조회 → 대시보드 URL 생성
      5. _status 전역 딕셔너리 업데이트

    반환값 예시:
      {"success": true, "enabled": true, "dashboard_url": "https://smith.langchain.com/..."}
    """
    result = toggle(req.enabled)
    return result
