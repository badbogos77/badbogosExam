"""
[학습] app/services/tavily_service.py — Tavily 웹 검색 (챗봇 전용, 무료 플랜 제한)

기출 PDF에서 근거를 찾지 못했고 사용자가 허용한 질문만 검색합니다.

무료(Researcher) 플랜 안에서만 쓰기 위한 확인 (하나라도 실패하면 검색하지 않음):
  1. Tavily 사용량 API(/usage)의 현재 플랜이 Researcher
  2. 이번 주기 사용량이 TAVILY_MONTHLY_LIMIT(과 플랜 한도)보다 적음
  3. 검색은 1 크레딧인 basic 방식만 사용 (자동 파라미터·요약·원문 요청 없음)
종량 과금(Pay-as-you-go)은 Tavily 대시보드에서 꺼 두세요. 이 코드는 그 설정을 바꿀 수 없습니다.

키와 질문 내용은 로그에 남기지 않습니다.
"""

import asyncio
import logging
import time

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

USAGE_URL = "https://api.tavily.com/usage"
FREE_PLAN = "researcher"
USAGE_TTL = 300        # 사용량 재확인 간격(초). /usage 는 10분에 10회로 제한됩니다
TIMEOUT = 10
MAX_QUERY = 300        # 외부로 보내는 질문의 최대 길이
MAX_RESULTS = 3
MAX_CONTENT = 500
MIN_SCORE = 0.5        # Tavily 관련도 점수가 이보다 낮은 결과는 근거로 쓰지 않음


def _number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def remaining_credits(usage: dict):
    """사용량 응답에서 (남은 검색 횟수, 0일 때의 사유)를 계산합니다."""
    account = usage.get("account") or {}
    if str(account.get("current_plan", "")).strip().lower() != FREE_PLAN:
        return 0, "plan"
    used, plan_limit = _number(account.get("plan_usage")), _number(account.get("plan_limit"))
    if used is None or plan_limit is None:
        return 0, "error"
    remaining = min(plan_limit, settings.tavily_monthly_limit) - used
    key = usage.get("key") or {}
    if _number(key.get("limit")) is not None:   # 키에 별도 한도가 설정된 경우
        remaining = min(remaining, key["limit"] - (_number(key.get("usage")) or 0))
    return max(int(remaining), 0), "limit"


class WebSearch:
    def __init__(self):
        self._lock = asyncio.Lock()
        self._state = None   # {"at": 확인 시각, "remaining": 남은 횟수, "reason": 사유}

    async def _fetch_usage(self) -> dict:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.get(
                USAGE_URL, headers={"Authorization": f"Bearer {settings.tavily_api_key}"})
            response.raise_for_status()
            return response.json()

    async def _call(self, query: str) -> dict:
        from tavily import AsyncTavilyClient
        async with AsyncTavilyClient(api_key=settings.tavily_api_key) as client:
            return await client.search(
                query, search_depth="basic", max_results=MAX_RESULTS,
                include_answer=False, include_raw_content=False, timeout=TIMEOUT)

    async def _reserve(self):
        """검색 1회분을 확보합니다. 확보하면 None, 아니면 사유를 돌려줍니다."""
        async with self._lock:
            if self._state is None or time.monotonic() - self._state["at"] > USAGE_TTL:
                try:
                    remaining, reason = remaining_credits(await self._fetch_usage())
                except Exception as e:   # 확인할 수 없으면 검색하지 않습니다
                    logger.warning("[Tavily] 사용량 확인 실패: %s", type(e).__name__)
                    remaining, reason = 0, "error"
                self._state = {"at": time.monotonic(), "remaining": remaining, "reason": reason}
            if self._state["remaining"] < 1:
                return self._state["reason"]
            self._state["remaining"] -= 1
            return None

    async def search(self, question: str) -> dict:
        """
        반환: {"status": "ok" | "unavailable" | "plan" | "limit" | "error" | "no_result",
               "sources": [{"title", "url", "content"}]}
        """
        if not settings.tavily_api_key:
            return {"status": "unavailable", "sources": []}
        if blocked := await self._reserve():
            logger.info("[Tavily] 검색하지 않음: %s", blocked)
            return {"status": blocked, "sources": []}
        try:
            response = await self._call(question[:MAX_QUERY])
        except Exception as e:
            name = type(e).__name__
            logger.warning("[Tavily] 검색 실패: %s", name)
            if name in ("UsageLimitExceededError", "ForbiddenError"):   # 429, 432, 433
                self._state = {"at": time.monotonic(), "remaining": 0, "reason": "limit"}
                return {"status": "limit", "sources": []}
            return {"status": "error", "sources": []}
        sources = [
            {"title": str(r.get("title", ""))[:200], "url": str(r["url"]),
             "content": str(r.get("content", ""))[:MAX_CONTENT]}
            for r in response.get("results", [])
            if str(r.get("url", "")).lower().startswith(("http://", "https://"))
            and (_number(r.get("score")) or 0) >= MIN_SCORE
        ][:MAX_RESULTS]
        return {"status": "ok" if sources else "no_result", "sources": sources}


web_search = WebSearch()
