import asyncio
import logging
from typing import Optional
from app.config import settings

logger = logging.getLogger(__name__)

# 정보처리감리사 관련 핵심 키워드 (신뢰도 계산에 사용)
_EXAM_KEYWORDS = [
    "정보처리감리사", "감리사", "정보시스템감리", "소프트웨어공학",
    "데이터베이스", "시스템구조", "보안", "사업계획",
    "기출문제", "시험", "출제", "핵심개념",
]

# 신뢰할 수 있는 도메인 (정부·공공기관·학술)
_TRUSTED_DOMAINS = [
    ".go.kr", ".ac.kr", ".edu", ".or.kr",
    "nca.or.kr", "nia.or.kr", "kisa.or.kr",
    "tta.or.kr", "itpe.or.kr",
]


class TavilyService:
    def __init__(self):
        self._client = None

    @property
    def enabled(self) -> bool:
        return settings.tavily_enabled

    def _get_client(self):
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
        """Tavily 웹 검색 실행. 결과와 신뢰도를 함께 반환합니다."""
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
            response = await loop.run_in_executor(
                None,
                lambda: client.search(
                    query=query,
                    max_results=max_results,
                    search_depth=search_depth,
                    include_answer=True,
                    include_raw_content=False,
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
        """학습자료 생성용 검색 (2개 쿼리 병렬 실행)"""
        q1 = f"{chapter} 정보처리감리사 기출 핵심개념"
        q2 = f"{subject} {chapter} 개념 정의 특징"
        r1, r2 = await asyncio.gather(
            self.search(q1, max_results=4),
            self.search(q2, max_results=3),
        )
        # 두 결과 병합 (중복 URL 제거)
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
    """신뢰도 점수 계산 (0.0 ~ 1.0)"""
    if not results:
        return {
            "score": 0.10, "level": "낮음", "label": "🔴 낮음",
            "sources_count": 0, "keyword_matches": 0,
            "avg_search_score": 0.0,
            "reason": "웹 검색 결과 없음",
            "breakdown": {"tavily": 0, "keyword": 0, "count": 0, "domain": 0, "answer": 0},
        }

    # ① Tavily 자체 관련도 점수 (0~1)
    tavily_scores = [r.get("score", 0.5) for r in results]
    avg_tavily = sum(tavily_scores) / len(tavily_scores)

    # ② 정보처리감리사 키워드 매칭
    all_text = " ".join(
        r.get("content", "") + " " + r.get("title", "") for r in results
    )
    keyword_hits = sum(1 for k in _EXAM_KEYWORDS if k in all_text)
    keyword_score = min(keyword_hits / 4, 1.0)  # 4개 이상이면 만점

    # ③ 결과 수 점수
    count_score = min(len(results) / 5, 1.0)

    # ④ 신뢰 도메인 점수
    trusted_count = sum(
        1 for r in results if any(d in r.get("url", "") for d in _TRUSTED_DOMAINS)
    )
    domain_score = min(trusted_count * 0.15, 0.30)

    # ⑤ Tavily 직접 답변 보너스
    answer_bonus = 0.10 if len(tavily_answer) > 50 else 0.0

    # 가중 합산
    score = (
        avg_tavily   * 0.45 +
        keyword_score * 0.25 +
        count_score   * 0.15 +
        domain_score  * 0.10 +
        answer_bonus  * 0.05
    )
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
    lines = []
    if tavily_answer:
        lines.append(f"[Tavily 요약 답변]\n{tavily_answer}\n")
    for i, r in enumerate(results[:5], 1):
        title = r.get("title", "")
        content = r.get("content", "")[:600]
        url = r.get("url", "")
        score = r.get("score", 0)
        lines.append(f"[출처 {i}] {title} (관련도: {score:.0%})\n{content}\n{url}")
    return "\n\n".join(lines)


def _no_api_confidence() -> dict:
    return {
        "score": 0.50, "level": "보통", "label": "⚪ 미검색",
        "sources_count": 0, "keyword_matches": 0, "avg_search_score": 0.0,
        "reason": "TAVILY_API_KEY 미설정 — LLM 지식만 사용",
        "breakdown": {},
    }


def _error_confidence(error: str) -> dict:
    return {
        "score": 0.30, "level": "낮음", "label": "🔴 낮음",
        "sources_count": 0, "keyword_matches": 0, "avg_search_score": 0.0,
        "reason": f"검색 오류: {error[:80]}",
        "breakdown": {},
    }


# 싱글톤
tavily = TavilyService()
