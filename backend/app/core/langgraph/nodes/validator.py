from app.services.llm_service import LLMService
from langchain_core.messages import HumanMessage

_svc = LLMService()


async def validate_answer(state: dict) -> dict:
    """QA 에이전트: 답변 품질 검증"""
    answer = state.get("answer", "")
    if len(answer) < 20:
        improved = answer + "\n\n(검증: 더 자세한 답변이 필요합니다.)"
        return {**state, "answer": improved}
    return state


async def validate_questions(state: dict) -> dict:
    """퀴즈 생성: 문제 품질 검증"""
    questions = state.get("generated_questions", [])
    valid = [
        q for q in questions
        if q.get("question") and len(q.get("options", [])) == 4
        and isinstance(q.get("correct_answer"), int)
    ]
    return {**state, "generated_questions": valid}


def quality_check(state: dict) -> str:
    """퀴즈 품질 분기: pass 또는 retry (80% 이상 생성 시 통과)"""
    questions = state.get("generated_questions", [])
    required = state.get("num_questions", 10)
    if len(questions) >= max(1, int(required * 0.8)):
        return "pass"
    return "retry"


def should_validate(state: dict) -> str:
    """QA 에이전트: 검증 필요 여부"""
    answer = state.get("answer", "")
    if len(answer) < 50:
        return "validate"
    return "end"
