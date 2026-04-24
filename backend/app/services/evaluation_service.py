"""
[학습] app/services/evaluation_service.py — RAG 답변 품질 평가 서비스

RAG(Retrieval-Augmented Generation) 시스템의 답변을 3가지 관점에서 평가합니다:
  1. 할루시네이션(Hallucination): 답변에 근거 없는 주장이 포함됐는지
  2. 문서 관련성(Document Relevance): 검색된 자료가 질문과 관련 있는지
  3. 답변 관련성(Answer Relevance): 답변이 질문을 충실하게 해결하는지

평가 방법:
  - LLM에게 평가 프롬프트를 보내 JSON 형식으로 점수를 받습니다 (LLM-as-a-Judge 패턴)
  - 받은 JSON에서 점수를 추출해 레벨/레이블/종합점수를 계산합니다
  - 실패 시 기본값(N/A)을 반환해 답변 생성이 중단되지 않도록 합니다
"""

import json
import logging
from typing import Optional
from langchain_core.messages import HumanMessage
from app.core.prompts.evaluation_prompts import EVALUATION_PROMPT, NO_CONTEXT_EVALUATION_PROMPT

logger = logging.getLogger(__name__)


async def evaluate_response(
    question: str,
    answer: str,
    context: str,
    llm,
) -> dict:
    """
    [학습] LLM으로 답변 품질을 평가합니다. (LLM-as-a-Judge 패턴)

    context가 있으면 3가지 평가(할루시네이션 + 문서관련성 + 답변관련성)를,
    없으면 2가지(할루시네이션·문서관련성은 N/A, 답변관련성만)를 평가합니다.

    JSON 파싱:
      LLM 응답에서 중괄호 { }를 찾아 JSON만 추출합니다.
      LLM이 ```json 코드블록으로 감싸거나 앞뒤 설명 텍스트를 추가해도 처리됩니다.
    """
    if not answer or len(answer.strip()) < 20:
        return _empty_evaluation("답변 내용 부족")

    has_context = bool(context and len(context.strip()) > 50)

    # 컨텍스트 유무에 따라 다른 평가 프롬프트 사용
    prompt = (EVALUATION_PROMPT if has_context else NO_CONTEXT_EVALUATION_PROMPT).format(
        question=question[:500],                    # 질문을 500자로 제한
        context=context[:2000] if has_context else "",  # 컨텍스트 2000자 제한
        answer=answer[:3000],                       # 답변 3000자 제한
    )

    try:
        response = await llm.ainvoke([HumanMessage(content=prompt)])
        raw = response.content.strip()

        # [학습] JSON 추출: "{ ... }" 구간만 파싱
        start = raw.find("{")
        end = raw.rfind("}") + 1   # rfind = 마지막 위치를 찾음, +1 = 포함
        if start == -1 or end == 0:
            logger.warning("[Eval] JSON 파싱 실패 — 기본값 사용")
            return _empty_evaluation("JSON 파싱 실패")

        parsed = json.loads(raw[start:end])
        return _enrich(parsed, has_context)

    except json.JSONDecodeError as e:
        logger.warning(f"[Eval] JSON decode error: {e}")
        return _empty_evaluation("JSON 파싱 오류")
    except Exception as e:
        logger.warning(f"[Eval] 평가 오류: {e}")
        return _empty_evaluation(str(e)[:100])


def _enrich(parsed: dict, has_context: bool) -> dict:
    """
    [학습] LLM이 반환한 원시 평가 JSON에 레벨·레이블·종합점수를 추가합니다.

    종합점수(overall) 계산:
      - 할루시네이션: (1.0 - score) × 0.40  (낮을수록 좋으므로 반전)
      - 문서 관련성 : score × 0.30
      - 답변 관련성 : score × 0.30
      합계는 가용한 지표만 사용 (None인 경우 제외)

    None 처리: 컨텍스트 없으면 할루시네이션·문서관련성 점수가 None입니다.
    """
    hall = parsed.get("hallucination", {})
    doc  = parsed.get("document_relevance", {})
    ans  = parsed.get("answer_relevance", {})

    hall_score = hall.get("score")      # None 가능 (컨텍스트 없는 경우)
    doc_score  = doc.get("score")       # None 가능
    ans_score  = ans.get("score", 0.5)  # 기본값 0.5

    def _label(score, invert=False):
        """
        [학습] 점수를 레벨/레이블 딕셔너리로 변환하는 내부 함수
        invert=True: 낮을수록 좋음 (할루시네이션 점수)
        """
        if score is None:
            return {"level": "N/A", "label": "⚪ N/A"}
        if invert:
            # 할루시네이션: 점수가 낮을수록 좋음 (0.0 = 할루시네이션 없음)
            if score <= 0.20: return {"level": "낮음", "label": "🟢 낮음"}
            if score <= 0.50: return {"level": "보통", "label": "🟡 보통"}
            return {"level": "높음", "label": "🔴 높음"}
        else:
            # 관련성: 점수가 높을수록 좋음
            if score >= 0.70: return {"level": "높음", "label": "🟢 높음"}
            if score >= 0.40: return {"level": "보통", "label": "🟡 보통"}
            return {"level": "낮음", "label": "🔴 낮음"}

    hall_lv = _label(hall_score, invert=True)
    doc_lv  = _label(doc_score)
    ans_lv  = _label(ans_score)

    # [학습] 종합 점수 계산 (None인 지표는 제외하고 비율 합산)
    scores = []
    weights = []
    if hall_score is not None:
        scores.append((1.0 - hall_score) * 0.40)   # 할루시네이션 반전
        weights.append(0.40)
    if doc_score is not None:
        scores.append(doc_score * 0.30)
        weights.append(0.30)
    scores.append(ans_score * 0.30)
    weights.append(0.30)

    # 유효한 가중치의 합으로 나눠 정규화
    overall = sum(scores) / sum(weights) if weights else 0.5
    overall = round(min(max(overall, 0.0), 1.0), 2)

    if overall >= 0.75:
        overall_label, recommendation = "🟢 우수", "신뢰할 수 있는 고품질 답변입니다."
    elif overall >= 0.50:
        overall_label, recommendation = "🟡 보통", "대체로 신뢰할 수 있으나 추가 확인을 권장합니다."
    else:
        overall_label, recommendation = "🔴 주의", "답변의 정확성을 별도로 검증하세요."

    # [학습] ** 언패킹으로 원본 딕셔너리 데이터 유지 + 새 필드 추가
    return {
        "hallucination": {
            **hall,          # LLM이 반환한 원본 필드 (unsupported_claims 등) 포함
            "score": hall_score,
            **hall_lv,       # level, label 추가
        },
        "document_relevance": {
            **doc,
            "score": doc_score,
            **doc_lv,
        },
        "answer_relevance": {
            **ans,
            "score": ans_score,
            **ans_lv,
        },
        "overall": {
            "score": overall,
            "label": overall_label,
            "recommendation": recommendation,
        },
        "has_context": has_context,
    }


def _empty_evaluation(reason: str) -> dict:
    """
    [학습] 평가 실패 시 반환하는 기본값 딕셔너리
    점수가 None이면 프론트엔드에서 "N/A"로 표시합니다.
    """
    na = {"score": None, "level": "N/A", "label": "⚪ N/A",
          "unsupported_claims": [], "supported_evidence": [],
          "useful_snippets": [], "covered_aspects": [], "missing_aspects": [],
          "assessment": reason}
    return {
        "hallucination":       {**na},
        "document_relevance":  {**na},
        "answer_relevance":    {**na},
        "overall": {"score": None, "label": "⚪ N/A", "recommendation": f"평가 불가: {reason}"},
        "has_context": False,
    }
