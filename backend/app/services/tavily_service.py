"""
[학습] app/services/tavily_service.py — Tavily 웹 검색 서비스 및 신뢰도 계산

Tavily는 LLM에 최적화된 웹 검색 API입니다.
일반 구글 검색과 달리 페이지 전문을 텍스트로 반환하므로 LLM 컨텍스트로 바로 사용할 수 있습니다.

주요 기능:
  1. search()        : 단일 쿼리 검색
  2. search_for_study(): 학습자료용 2개 쿼리 병렬 검색 (asyncio.gather)
  3. calculate_confidence(): 5가지 지표로 검색 신뢰도를 0.0~1.0으로 계산

신뢰도 계산 5가지 지표 (가중치 합산):
  ① Tavily 자체 관련도 점수 × 0.45 (가장 중요)
  ② 정보처리감리사 키워드 매칭 × 0.25
  ③ 결과 수 점수 × 0.15
  ④ 신뢰 도메인(.go.kr 등) × 0.10
  ⑤ Tavily 직접 답변 보너스 × 0.05
"""

import asyncio
import logging
from typing import Optional
from app.config import settings

logger = logging.getLogger(__name__)

# [학습] 정보처리감리사 관련 핵심 키워드 (신뢰도 계산에서 ② 지표로 사용)
_EXAM_KEYWORDS = [
    "정보처리감리사", "감리사", "정보시스템감리", "소프트웨어공학",
    "데이터베이스", "시스템구조", "보안", "사업계획",
    "기출문제", "시험", "출제", "핵심개념",
]

# [학습] 신뢰할 수 있는 공공/학술 도메인 (④ 지표로 사용)
_TRUSTED_DOMAINS = [
    ".go.kr", ".ac.kr", ".edu", ".or.kr",
    "nca.or.kr", "nia.or.kr", "kisa.or.kr",
    "tta.or.kr", "itpe.or.kr",
]


class TavilyService:
    def __init__(self):
        # [학습] 지연 초기화 — API Key가 없을 때 TavilyClient 임포트 오류를 피합니다
        self._client = None

    @property
    def enabled(self) -> bool:
        """TAVILY_API_KEY 설정 여부를 반환합니다."""
        return settings.tavily_enabled

    def _get_client(self):
        """
        [학습] TavilyClient를 처음 호출 시에만 생성합니다 (싱글톤 패턴).
        임포트를 메서드 내부에서 해 Tavily가 설치되지 않아도 앱이 실행되도록 합니다.
        """
        if self._client is None:
            from tavily import TavilyClient
            self._client = TavilyClient(api_key=settings.tavily_api_key)
        return self._client

    async def search(
        self,
        query: str,
        max_results: int = 5,
        search_depth: str = "advanced",
    ) -> dict:
        """
        [학습] Tavily 웹 검색을 비동기로 실행합니다.

        Tavily 클라이언트는 동기(sync) 라이브러리이므로
        asyncio.get_event_loop().run_in_executor()로 스레드 풀에서 실행합니다.
        (run_in_executor = 블로킹 코드를 별도 스레드에서 실행해 이벤트 루프를 차단하지 않음)

        search_depth="advanced": 더 깊은 검색 (시간이 더 걸리지만 품질이 높음)
        include_answer=True: Tavily가 자체적으로 요약 답변을 생성해 반환

        API Key가 없으면 검색 없이 기본값을 반환합니다.
        """
        if not self.enabled:
            logger.info("[Tavily] API Key 미설정 — 검색 건너뜀")
            return {
                "results": [],
                "context": "",
                "confidence": _no_api_confidence(),
                "query": query,
                "tavily_answer": "",
            }

        try:
            client = self._get_client()
            loop = asyncio.get_event_loop()
            # [학습] run_in_executor(None, 람다) = 기본 스레드 풀에서 동기 함수 실행
            response = await loop.run_in_executor(
                None,
                lambda: client.search(
                    query=query,
                    max_results=max_results,
                    search_depth=search_depth,
                    include_answer=True,         # Tavily 자체 요약 답변 포함
                    include_raw_content=False,   # 원문 HTML 제외 (토큰 절약)
                ),
            )
            results = response.get("results", [])
            tavily_answer = response.get("answer", "")
            confidence = calculate_confidence(results, query, tavily_answer)
            context = _format_context(results, tavily_answer)
            logger.info(
                f"[Tavily] '{query[:40]}...' → {len(results)}건, "
                f"신뢰도={confidence['label']} ({confidence['score']})"
            )
            return {
                "results": results,
                "context": context,
                "confidence": confidence,
                "query": query,
                "tavily_answer": tavily_answer,
            }
        except Exception as e:
            logger.warning(f"[Tavily] 검색 오류: {e}")
            return {
                "results": [],
                "context": "",
                "confidence": _error_confidence(str(e)),
                "query": query,
                "tavily_answer": "",
            }

    async def search_for_study(self, subject: str, chapter: str) -> dict:
        """
        [학습] 학습자료 생성을 위한 2개 쿼리 병렬 검색

        asyncio.gather() = 여러 비동기 작업을 동시에 실행합니다.
        순차 실행(await a; await b) 대비 시간을 거의 절반으로 줄입니다.
        r1, r2 = await gather(task1, task2) → 두 작업이 완료되면 언팩됩니다.
        """
        q1 = f"{chapter} 정보처리감리사 기출 핵심개념"
        q2 = f"{subject} {chapter} 개념 정의 특징"
        r1, r2 = await asyncio.gather(
            self.search(q1, max_results=4),
            self.search(q2, max_results=3),
        )
        # [학습] seen_urls set으로 중복 URL 제거 (set은 O(1) 검색)
        seen_urls = set()
        merged_results = []
        for r in r1["results"] + r2["results"]:
            if r.get("url") not in seen_urls:
                merged_results.append(r)
                seen_urls.add(r.get("url", ""))

        merged_answer = "\n".join(filter(None, [r1["tavily_answer"], r2["tavily_answer"]]))
        confidence = calculate_confidence(merged_results, f"{subject} {chapter}", merged_answer)
        return {
            "results": merged_results,
            "context": _format_context(merged_results, merged_answer),
            "confidence": confidence,
            "queries": [q1, q2],
        }


def calculate_confidence(results: list, query: str, tavily_answer: str = "") -> dict:
    """
    [학습] 검색 결과의 신뢰도를 0.0~1.0으로 계산합니다.

    5가지 지표의 가중 평균으로 최종 점수를 산출합니다:
      ① avg_tavily × 0.45   : Tavily 검색 엔진의 관련도 점수
      ② keyword_score × 0.25: 정보처리감리사 키워드 매칭 비율
      ③ count_score × 0.15  : 검색 결과 수 (5개 이상이면 만점)
      ④ domain_score × 0.10 : 공공기관/학술 도메인 비율
      ⑤ answer_bonus × 0.05 : Tavily 직접 답변 존재 보너스

    최종 점수 → 레벨 분류:
      ≥ 0.70 → 🟢 높음
      ≥ 0.40 → 🟡 보통
      < 0.40 → 🔴 낮음
    """
    if not results:
        return {
            "score": 0.10, "level": "낮음", "label": "🔴 낮음",
            "sources_count": 0, "keyword_matches": 0,
            "avg_search_score": 0.0,
            "reason": "웹 검색 결과 없음",
            "breakdown": {"tavily": 0, "keyword": 0, "count": 0, "domain": 0, "answer": 0},
        }

    # ① Tavily 자체 관련도 점수 (각 결과의 score 평균)
    tavily_scores = [r.get("score", 0.5) for r in results]
    avg_tavily = sum(tavily_scores) / len(tavily_scores)

    # ② 정보처리감리사 키워드 매칭 (전체 텍스트에서 키워드 등장 개수)
    all_text = " ".join(
        r.get("content", "") + " " + r.get("title", "") for r in results
    )
    keyword_hits = sum(1 for k in _EXAM_KEYWORDS if k in all_text)
    keyword_score = min(keyword_hits / 4, 1.0)  # 4개 이상이면 1.0 (만점)

    # ③ 결과 수 점수 (5개 이상이면 1.0)
    count_score = min(len(results) / 5, 1.0)

    # ④ 신뢰 도메인 점수 (결과당 0.15점, 최대 0.30)
    trusted_count = sum(
        1 for r in results if any(d in r.get("url", "") for d in _TRUSTED_DOMAINS)
    )
    domain_score = min(trusted_count * 0.15, 0.30)

    # ⑤ Tavily 직접 답변 보너스 (50자 이상이면 +0.10)
    answer_bonus = 0.10 if len(tavily_answer) > 50 else 0.0

    # 가중 합산 (합계 = 0.45 + 0.25 + 0.15 + 0.10 + 0.05 = 1.00)
    score = (
        avg_tavily   * 0.45 +
        keyword_score * 0.25 +
        count_score   * 0.15 +
        domain_score  * 0.10 +
        answer_bonus  * 0.05
    )
    # 0.0~1.0 범위로 클램핑
    score = round(min(max(score, 0.0), 1.0), 2)

    if score >= 0.70:
        level, label = "높음", "🟢 높음"
    elif score >= 0.40:
        level, label = "보통", "🟡 보통"
    else:
        level, label = "낮음", "🔴 낮음"

    return {
        "score": score,
        "level": level,
        "label": label,
        "sources_count": len(results),
        "keyword_matches": keyword_hits,
        "avg_search_score": round(avg_tavily, 2),
        "trusted_sources": trusted_count,
        "reason": (
            f"검색 {len(results)}건 · 관련 키워드 {keyword_hits}개 매칭 · "
            f"평균 관련도 {avg_tavily:.0%}"
            + (f" · 신뢰 도메인 {trusted_count}건" if trusted_count else "")
        ),
        "breakdown": {
            "tavily":  round(avg_tavily * 0.45, 3),
            "keyword": round(keyword_score * 0.25, 3),
            "count":   round(count_score * 0.15, 3),
            "domain":  round(domain_score * 0.10, 3),
            "answer":  round(answer_bonus * 0.05, 3),
        },
    }


def _format_context(results: list, tavily_answer: str = "") -> str:
    """
    [학습] 검색 결과를 LLM 컨텍스트용 텍스트로 포맷합니다.

    Tavily 요약 답변을 먼저 추가하고, 각 결과를 [출처 N] 형식으로 나열합니다.
    content를 600자로 자르는 이유: LLM의 컨텍스트 토큰 사용량을 줄이기 위해
    """
    lines = []
    if tavily_answer:
        lines.append(f"[Tavily 요약 답변]\n{tavily_answer}\n")
    for i, r in enumerate(results[:5], 1):
        title = r.get("title", "")
        content = r.get("content", "")[:600]  # 600자 이내로 자름
        url = r.get("url", "")
        score = r.get("score", 0)
        lines.append(f"[출처 {i}] {title} (관련도: {score:.0%})\n{content}\n{url}")
    return "\n\n".join(lines)


def _no_api_confidence() -> dict:
    """API Key가 없을 때 반환하는 기본 신뢰도 (웹 검색 없이 LLM 지식만 사용)"""
    return {
        "score": 0.50, "level": "보통", "label": "⚪ 미검색",
        "sources_count": 0, "keyword_matches": 0, "avg_search_score": 0.0,
        "reason": "TAVILY_API_KEY 미설정 — LLM 지식만 사용",
        "breakdown": {},
    }


def _error_confidence(error: str) -> dict:
    """검색 오류 시 반환하는 낮은 신뢰도"""
    return {
        "score": 0.30, "level": "낮음", "label": "🔴 낮음",
        "sources_count": 0, "keyword_matches": 0, "avg_search_score": 0.0,
        "reason": f"검색 오류: {error[:80]}",
        "breakdown": {},
    }


# [학습] 모듈 수준 싱글톤 — 앱 전체에서 하나의 인스턴스를 공유합니다
# from app.services.tavily_service import tavily
tavily = TavilyService()
