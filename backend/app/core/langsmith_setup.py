import os
import logging
from typing import Optional
from app.config import settings

logger = logging.getLogger(__name__)

_status: dict = {}
_runtime_enabled: Optional[bool] = None  # None이면 환경변수 설정 사용


def _apply_env(enabled: bool):
    """LANGCHAIN_ 환경변수를 런타임에 반영"""
    if enabled:
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGCHAIN_API_KEY"]     = settings.langsmith_api_key or ""
        os.environ["LANGCHAIN_PROJECT"]     = settings.langsmith_project
        os.environ["LANGCHAIN_ENDPOINT"]    = settings.langchain_endpoint
    else:
        os.environ["LANGCHAIN_TRACING_V2"] = "false"


def is_enabled() -> bool:
    """런타임 토글이 설정된 경우 우선 적용, 아니면 환경변수 기반"""
    if _runtime_enabled is not None:
        return _runtime_enabled and bool(settings.langsmith_api_key)
    return settings.langsmith_enabled


def toggle(enabled: bool) -> dict:
    """런타임에서 LangSmith 활성화/비활성화 (재시작 없이 적용)"""
    global _runtime_enabled

    if enabled and not settings.langsmith_api_key:
        return {
            "success": False,
            "enabled": False,
            "reason": ".env에 LANGSMITH_API_KEY(또는 LANGCHAIN_API_KEY)가 설정되지 않았습니다.",
        }

    _runtime_enabled = enabled
    _apply_env(enabled)

    if enabled:
        # UUID 기반 대시보드 URL 조회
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
                client.create_project(settings.langsmith_project)
                project = client.read_project(project_name=settings.langsmith_project)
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

        # 프로젝트 UUID 조회 (없으면 생성)
        try:
            project = client.read_project(project_name=settings.langsmith_project)
        except Exception:
            client.create_project(settings.langsmith_project)
            project = client.read_project(project_name=settings.langsmith_project)
            logger.info(f"[LangSmith] 프로젝트 생성: '{settings.langsmith_project}'")

        # 올바른 UUID 기반 대시보드 URL 생성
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
        logger.warning(f"[LangSmith] 연결 실패: {e}")
        _runtime_enabled = False
        return {"enabled": False, "reason": str(e), "project": settings.langsmith_project, "dashboard_url": None}


def get_status() -> dict:
    return _status


def set_status(status: dict):
    global _status
    _status = status
