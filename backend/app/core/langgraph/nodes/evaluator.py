from app.services.llm_service import LLMService
from app.services.evaluation_service import evaluate_response

_svc = LLMService()


async def evaluate_qa_response(state: dict) -> dict:
    """QA 에이전트 답변에 대한 할루시네이션·관련성 평가"""
    llm = _svc.get_llm(
        state["session_token"],
        run_name="품질 평가",
        tags=["evaluate", "qa"],
    )
    context = "\n\n".join(state.get("context", []))
    evaluation = await evaluate_response(
        question=state.get("question", ""),
        answer=state.get("answer", ""),
        context=context,
        llm=llm,
    )
    return {**state, "evaluation": evaluation}


async def evaluate_study_content(state: dict) -> dict:
    """학습자료 내용에 대한 할루시네이션·관련성 평가"""
    llm = _svc.get_llm(
        state["session_token"],
        run_name="학습자료 품질 평가",
        tags=["evaluate", "study"],
    )
    context_parts = state.get("raw_content", [])
    context = "\n\n".join(context_parts[:3])  # 검색 자료 앞 3개만 사용

    question = f"{state.get('subject', '')} - {state.get('chapter', '')} 핵심 개념 정리"
    answer = state.get("organized_content", "")

    evaluation = await evaluate_response(
        question=question,
        answer=answer,
        context=context,
        llm=llm,
    )
    return {**state, "evaluation": evaluation}
