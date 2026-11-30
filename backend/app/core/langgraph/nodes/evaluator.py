"""
[학습] app/core/langgraph/nodes/evaluator.py — LangGraph 평가 노드

Study Organizer 워크플로우에서 정리한 학습자료의 품질을 평가합니다.
evaluation_service.evaluate_response()를 호출해 할루시네이션과 관련성을 측정합니다.

평가 결과는 state["evaluation"]에 저장되어 API 응답에 포함됩니다.
프론트엔드에서는 이 정보를 품질 배지(🟢/🟡/🔴)로 표시합니다.
"""

from app.services.llm_service import LLMService
from app.services.evaluation_service import evaluate_response
from app.config import settings
from app.core.subjects import subject_name

_svc = LLMService()


async def evaluate_study_content(state: dict) -> dict:
    """
    [학습] 학습자료 정리 내용의 품질을 평가하는 노드

    Study Organizer 워크플로우에서 organize_by_topic 노드 다음에 실행됩니다.
    평가할 question을 "과목 - 챕터 핵심 개념 정리"로 설정합니다.
    context는 원본 기출 자료(raw_content) 앞 3개만 사용합니다 (토큰 절약).

    tags=["evaluate", "study"] → 챗봇 평가와 구분됩니다.

    STUDY_EVALUATION_ENABLED=false(기본)이면 LLM을 호출하지 않습니다.
    """
    if not settings.study_evaluation_enabled:
        return {**state, "evaluation": {}}
    llm = _svc.get_llm(
        run_name="학습자료 품질 평가",
        tags=["evaluate", "study"],
        temperature=0,
    )
    context_parts = state.get("raw_content", [])
    context = "\n\n".join(context_parts[:3])   # 앞 3개만 사용

    # 학습자료 정리에 대한 "가상의 질문"을 설정해 평가합니다
    question = f"{subject_name(state.get('subject', ''))} - {state.get('chapter', '')} 핵심 개념 정리"
    answer = state.get("organized_content", "")

    evaluation = await evaluate_response(
        question=question,
        answer=answer,
        context=context,
        llm=llm,
    )
    return {**state, "evaluation": evaluation}
