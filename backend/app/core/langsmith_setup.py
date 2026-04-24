"""
[학습] app/core/langsmith_setup.py — LangSmith 초기화 및 런타임 토글

LangSmith는 LangChain 앱의 LLM 호출을 추적(trace)하는 모니터링 플랫폼입니다.
각 LLM 호출의 입력/출력/지연시간/비용을 대시보드에서 시각화합니다.

런타임 토글 설계:
  _runtime_enabled 전역 변수로 서버 재시작 없이 ON/OFF를 전환합니다.
  우선순위: _runtime_enabled > 환경변수(LANGCHAIN_TRACING_V2)

중요 버그 수정 이력:
  초기 버전은 dashboard_url을 프로젝트 이름으로 생성했습니다.
  (예: https://smith.langchain.com/projects/p/RAGEXAM)
  LangSmith는 이름이 아닌 UUID를 요구하므로 "Invalid tracing project ID" 오류가 발생했습니다.
  현재는 client.read_project()로 UUID를 조회해 올바른 URL을 생성합니다.
  (예: https://smith.langchain.com/o/{tenant_id}/projects/p/{project_uuid})
"""

import os
import logging
from typing import Optional
from app.config import settings

logger = logging.getLogger(__name__)

# [학습] 모듈 수준 전역 변수로 현재 상태를 유지합니다
_status: dict = {}

# [학습] None = 설정하지 않음 (환경변수 기반 동작)
# True/False = 런타임에서 명시적으로 설정한 값 (환경변수보다 우선)
_runtime_enabled: Optional[bool] = None


def _apply_env(enabled: bool):
    """
    [학습] os.environ을 직접 수정해 LangChain 내부에 트레이싱 설정을 반영합니다.

    LangChain은 LANGCHAIN_TRACING_V2 환경변수를 실시간으로 읽습니다.
    Python 코드에서 os.environ을 수정하면 실행 중에도 즉시 반영됩니다.

    활성화 시: API 키, 프로젝트명, 엔드포인트 URL도 함께 설정합니다.
    비활성화 시: LANGCHAIN_TRACING_V2만 "false"로 설정합니다.
    """
    if enabled:
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGCHAIN_API_KEY"]     = settings.langsmith_api_key or ""
        os.environ["LANGCHAIN_PROJECT"]     = settings.langsmith_project
        os.environ["LANGCHAIN_ENDPOINT"]    = settings.langchain_endpoint
    else:
        os.environ["LANGCHAIN_TRACING_V2"] = "false"


def is_enabled() -> bool:
    """
    [학습] 현재 LangSmith 활성화 여부를 반환합니다.

    우선순위:
      1. _runtime_enabled가 설정된 경우: API 키 존재 여부와 AND 조건
      2. 설정되지 않은 경우: settings.langsmith_enabled (환경변수 기반)

    LLMService.get_llm()에서 with_config() 적용 여부를 결정할 때 호출합니다.
    (settings.langsmith_enabled 대신 이 함수를 사용해야 런타임 토글이 반영됩니다)
    """
    if _runtime_enabled is not None:
        # 런타임 값이 있으면 우선 사용 (단, API 키 없으면 항상 False)
        return _runtime_enabled and bool(settings.langsmith_api_key)
    return settings.langsmith_enabled


def toggle(enabled: bool) -> dict:
    """
    [학습] 런타임에서 LangSmith를 활성화 또는 비활성화합니다.

    성공 시: {"success": True, "enabled": ..., "dashboard_url": ...}
    실패 시: {"success": False, "enabled": False, "reason": "API 키 없음"}

    활성화 시 dashboard_url 생성 과정:
      1. LangSmith Client 인스턴스 생성 (API 키 + 엔드포인트 URL)
      2. client.read_project(project_name=이름) → project 객체 (UUID 포함)
         (프로젝트가 없으면 create_project로 생성 후 다시 조회)
      3. project.id       = 프로젝트 UUID
      4. project.tenant_id = 조직(Organization) UUID
      5. UUID 기반 URL 생성:
         - tenant_id 있음: /o/{tenant_id}/projects/p/{project_id}
         - tenant_id 없음: /projects/p/{project_id}
    """
    global _runtime_enabled

    # API 키 없이 활성화 시도 → 즉시 실패 반환
    if enabled and not settings.langsmith_api_key:
        return {
            "success": False,
            "enabled": False,
            "reason": ".env에 LANGSMITH_API_KEY(또는 LANGCHAIN_API_KEY)가 설정되지 않았습니다.",
        }

    _runtime_enabled = enabled
    _apply_env(enabled)

    if enabled:
        dashboard_url = None
        try:
            from langsmith import Client
            client = Client(
                api_key=settings.langsmith_api_key,
                api_url=settings.langchain_endpoint,
            )
            try:
                project = client.read_project(project_name=settings.langsmith_project)
            except Exception:
                # 프로젝트가 없으면 생성 후 다시 조회
                client.create_project(settings.langsmith_project)
                project = client.read_project(project_name=settings.langsmith_project)

            # [학습] UUID 기반 대시보드 URL 생성 (이름 기반 URL은 Invalid ID 오류 발생)
            project_id = str(project.id)
            tenant_id  = str(project.tenant_id) if hasattr(project, "tenant_id") else None
            dashboard_url = (
                f"https://smith.langchain.com/o/{tenant_id}/projects/p/{project_id}"
                if tenant_id
                else f"https://smith.langchain.com/projects/p/{project_id}"
            )
        except Exception as e:
            logger.warning(f"[LangSmith] 대시보드 URL 조회 실패: {e}")

        new_status = {
            "enabled": True,
            "project": settings.langsmith_project,
            "endpoint": settings.langchain_endpoint,
            "dashboard_url": dashboard_url,
            "reason": None,
        }
        logger.info(f"[LangSmith] 런타임 활성화 ✅ 프로젝트='{settings.langsmith_project}'")
    else:
        new_status = {
            "enabled": False,
            "project": settings.langsmith_project,
            "endpoint": settings.langchain_endpoint,
            "dashboard_url": None,
            "reason": "사용자가 비활성화함",
        }
        logger.info("[LangSmith] 런타임 비활성화")

    set_status(new_status)
    return {"success": True, "enabled": enabled, **new_status}


def init_langsmith() -> dict:
    """
    [학습] 서버 시작 시 LangSmith를 초기화합니다. (main.py의 startup 이벤트에서 호출)

    settings.langsmith_enabled = False이면 즉시 비활성화 상태로 반환합니다.
    (API 키 미설정 또는 LANGCHAIN_TRACING_V2=false 인 경우)

    True이면:
      1. os.environ에 LangChain 트레이싱 환경변수 적용
      2. LangSmith Client로 프로젝트 UUID 조회 (없으면 자동 생성)
      3. 올바른 UUID 기반 대시보드 URL 생성
      4. _runtime_enabled = True로 설정

    연결 실패 시 _runtime_enabled = False로 초기화합니다.
    (네트워크 오류, 잘못된 API 키 등)
    """
    global _runtime_enabled

    if not settings.langsmith_enabled:
        reason = (
            "LANGSMITH_API_KEY 미설정"
            if not settings.langsmith_api_key
            else "LANGCHAIN_TRACING_V2=false"
        )
        logger.info(f"[LangSmith] 비활성화 ({reason})")
        _runtime_enabled = False
        return {"enabled": False, "reason": reason, "project": settings.langsmith_project, "dashboard_url": None}

    _apply_env(True)
    _runtime_enabled = True

    try:
        from langsmith import Client
        client = Client(
            api_key=settings.langsmith_api_key,
            api_url=settings.langchain_endpoint,
        )

        # [학습] 프로젝트 UUID 조회 (없으면 생성 후 재조회)
        try:
            project = client.read_project(project_name=settings.langsmith_project)
        except Exception:
            client.create_project(settings.langsmith_project)
            project = client.read_project(project_name=settings.langsmith_project)
            logger.info(f"[LangSmith] 프로젝트 생성: '{settings.langsmith_project}'")

        # [학습] 올바른 UUID 기반 대시보드 URL 생성
        # project.id       = 프로젝트 UUID (예: "550e8400-e29b-41d4-a716-446655440000")
        # project.tenant_id = 조직 UUID (hasattr 체크로 없는 경우도 처리)
        project_id  = str(project.id)
        tenant_id   = str(project.tenant_id) if hasattr(project, "tenant_id") else None
        dashboard_url = (
            f"https://smith.langchain.com/o/{tenant_id}/projects/p/{project_id}"
            if tenant_id
            else f"https://smith.langchain.com/projects/p/{project_id}"
        )

        logger.info(f"[LangSmith] 활성화 ✅ 프로젝트='{settings.langsmith_project}' id={project_id}")
        return {
            "enabled": True,
            "project": settings.langsmith_project,
            "endpoint": settings.langchain_endpoint,
            "dashboard_url": dashboard_url,
            "reason": None,
        }
    except Exception as e:
        # 연결 실패 시 비활성화 (서버는 계속 정상 동작)
        logger.warning(f"[LangSmith] 연결 실패: {e}")
        _runtime_enabled = False
        return {"enabled": False, "reason": str(e), "project": settings.langsmith_project, "dashboard_url": None}


def get_status() -> dict:
    """현재 LangSmith 상태 딕셔너리를 반환합니다."""
    return _status


def set_status(status: dict):
    """LangSmith 상태 딕셔너리를 업데이트합니다."""
    global _status
    _status = status
