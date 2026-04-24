"""
[학습] app/core/langgraph/nodes/evaluator.py — LangGraph 평가 노드

QA Agent와 Study Organizer 워크플로우의 최종 단계에서 품질을 평가합니다.
evaluation_service.evaluate_response()를 호출해 할루시네이션과 관련성을 측정합니다.

평가 결과는 state["evaluation"]에 저장되어 API 응답에 포함됩니다.
프론트엔드에서는 이 정보를 품질 배지(🟢/🟡/🔴)로 표시합니다.
"""

from app.services.llm_service import LLMService
from app.services.evaluation_service import evaluate_response

_svc = LLMService()


async def evaluate_qa_response(state: dict) -> dict:
    """
    [학습] QA Agent 답변의 품질을 평가하는 노드

    평가 입력:
      - question  : 사용자 원본 질문
      - answer    : generate_answer 노드가 생성한 답변
      - context   : retrieve_with_tavily 노드가 수집한 검색 결과

    평가 결과(evaluation 딕셔너리):
      - hallucination: 답변에 근거 없는 주장이 있는지
      - document_relevance: 검색 자료가 질문과 관련 있는지
      - answer_relevance: 답변이 질문을 충실히 해결하는지
      - overall: 종합 품질 점수

    tags=["evaluate", "qa"] → LangSmith에서 평가 단계를 별도로 필터링할 수 있습니다.
    """
    llm = _svc.get_llm(
        state["session_token"],
        run_name="품질 평가",
        tags=["evaluate", "qa"],
    )
    # [학습] state["context"]는 리스트이므로 "\n\n"으로 연결해 문자열로 만듭니다
    context = "\n\n".join(state.get("context", []))
    evaluation = await evaluate_response(
        question=state.get("question", ""),
        answer=state.get("answer", ""),
        context=context,
        llm=llm,
    )
    return {**state, "evaluation": evaluation}


async def evaluate_study_content(state: dict) -> dict:
    """
    [학습] 학습자료 정리 내용의 품질을 평가하는 노드

    Study Organizer 워크플로우에서 organize_by_topic 노드 다음에 실행됩니다.
    평가할 question을 "과목 - 챕터 핵심 개념 정리"로 설정합니다.
    context는 원본 기출 자료(raw_content) 앞 3개만 사용합니다 (토큰 절약).

    tags=["evaluate", "study"] → QA 평가와 구분됩니다.
    """
    llm = _svc.get_llm(
        state["session_token"],
        run_name="학습자료 품질 평가",
        tags=["evaluate", "study"],
    )
    context_parts = state.get("raw_content", [])
    context = "\n\n".join(context_parts[:3])   # 앞 3개만 사용

    # 학습자료 정리에 대한 "가상의 질문"을 설정해 평가합니다
    question = f"{state.get('subject', '')} - {state.get('chapter', '')} 핵심 개념 정리"
    answer = state.get("organized_content", "")

    evaluation = await evaluate_response(
        question=question,
        answer=answer,
        context=context,
        llm=llm,
    )
    return {**state, "evaluation": evaluation}
