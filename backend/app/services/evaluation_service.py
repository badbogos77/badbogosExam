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
    할루시네이션 + 문서관련성 + 답변관련성을 단일 LLM 호출로 평가합니다.
    LLM 호출 실패 시 기본값을 반환합니다.
    """
    if not answer or len(answer.strip()) < 20:
        return _empty_evaluation("답변 내용 부족")

    has_context = bool(context and len(context.strip()) > 50)

    prompt = (EVALUATION_PROMPT if has_context else NO_CONTEXT_EVALUATION_PROMPT).format(
        question=question[:500],
        context=context[:2000] if has_context else "",
        answer=answer[:3000],
    )

    try:
        response = await llm.ainvoke([HumanMessage(content=prompt)])
        raw = response.content.strip()
        # JSON 블록 추출 (```json ... ``` 또는 { ... })
        start = raw.find("{")
        end = raw.rfind("}") + 1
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
    """원시 파싱 결과에 레벨·레이블·종합점수 등을 추가합니다."""
    hall = parsed.get("hallucination", {})
    doc  = parsed.get("document_relevance", {})
    ans  = parsed.get("answer_relevance", {})

    hall_score = hall.get("score")     # None 가능
    doc_score  = doc.get("score")      # None 가능
    ans_score  = ans.get("score", 0.5)

    def _label(score, invert=False):
        """score → 레벨/레이블. invert=True이면 낮을수록 좋음(할루시네이션)."""
        if score is None:
            return {"level": "N/A", "label": "⚪ N/A"}
        if invert:
            # 할루시네이션: 낮을수록 좋음
            if score <= 0.20: return {"level": "낮음", "label": "🟢 낮음"}
            if score <= 0.50: return {"level": "보통", "label": "🟡 보통"}
            return {"level": "높음", "label": "🔴 높음"}
        else:
            if score >= 0.70: return {"level": "높음", "label": "🟢 높음"}
            if score >= 0.40: return {"level": "보통", "label": "🟡 보통"}
            return {"level": "낮음", "label": "🔴 낮음"}

    hall_lv = _label(hall_score, invert=True)
    doc_lv  = _label(doc_score)
    ans_lv  = _label(ans_score)

    # 종합 품질 점수 계산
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

    overall = sum(scores) / sum(weights) if weights else 0.5
    overall = round(min(max(overall, 0.0), 1.0), 2)

    if overall >= 0.75:
        overall_label, recommendation = "🟢 우수", "신뢰할 수 있는 고품질 답변입니다."
    elif overall >= 0.50:
        overall_label, recommendation = "🟡 보통", "대체로 신뢰할 수 있으나 추가 확인을 권장합니다."
    else:
        overall_label, recommendation = "🔴 주의", "답변의 정확성을 별도로 검증하세요."

    return {
        "hallucination": {
            **hall,
            "score": hall_score,
            **hall_lv,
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
