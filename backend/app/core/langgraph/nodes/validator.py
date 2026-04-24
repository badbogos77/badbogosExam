"""
[학습] app/core/langgraph/nodes/validator.py — 품질 검증 노드 및 조건부 엣지 함수

LangGraph에서 조건부 엣지(conditional edge)란 다음 노드를 동적으로 결정하는 함수입니다.
일반 노드: state → 업데이트된 state 반환
조건부 엣지 함수: state → 다음 노드 이름(문자열) 반환

사용 위치:
  - validate_answer, validate_questions: 일반 노드 (state 변환)
  - quality_check, should_validate: 조건부 엣지 함수 (경로 결정)
"""

from app.services.llm_service import LLMService
from langchain_core.messages import HumanMessage

_svc = LLMService()


async def validate_answer(state: dict) -> dict:
    """
    [학습] QA Agent 노드: 답변 품질을 기본 검증합니다.

    답변이 20자 미만으로 너무 짧으면 "(검증: 더 자세한 답변이 필요합니다.)" 메시지를 추가합니다.
    실질적인 재생성이 아닌 경고 메시지 추가만 합니다.
    """
    answer = state.get("answer", "")
    if len(answer) < 20:
        improved = answer + "\n\n(검증: 더 자세한 답변이 필요합니다.)"
        return {**state, "answer": improved}
    return state


async def validate_questions(state: dict) -> dict:
    """
    [학습] Quiz Generator 노드: 생성된 문제의 형식을 검증합니다.

    유효한 문제 조건:
      1. question 필드가 존재하고 비어있지 않을 것
      2. options 리스트가 정확히 4개일 것
      3. correct_answer가 정수(int)일 것

    조건을 충족하지 못한 문제는 필터링합니다.
    """
    questions = state.get("generated_questions", [])
    valid = [
        q for q in questions
        if q.get("question")                        # 문제 내용 존재
        and len(q.get("options", [])) == 4          # 보기 정확히 4개
        and isinstance(q.get("correct_answer"), int) # 정답이 정수
    ]
    return {**state, "generated_questions": valid}


def quality_check(state: dict) -> str:
    """
    [학습] 조건부 엣지 함수: 퀴즈 품질 기준을 확인해 경로를 결정합니다.

    반환값이 노드 이름으로 사용됩니다:
      "pass"  → add_explanations 노드로 이동 (완료)
      "retry" → generate_variations 노드로 재시도

    80% 기준 (int(required * 0.8)):
      10문제 요청 → 8개 이상이면 통과
      이전에는 50% 기준이었으나, 품질 향상을 위해 80%로 상향 조정했습니다.

    add_conditional_edges(
        "validate_quality",
        quality_check,                        ← 이 함수
        {"pass": "add_explanations", "retry": "generate_variations"}
    )
    """
    questions = state.get("generated_questions", [])
    required = state.get("num_questions", 10)
    if len(questions) >= max(1, int(required * 0.8)):  # 80% 이상이면 통과
        return "pass"
    return "retry"


def should_validate(state: dict) -> str:
    """
    [학습] 조건부 엣지 함수: QA 답변이 검증이 필요한지 결정합니다.

    반환값이 노드 이름으로 사용됩니다:
      "validate" → validate_answer 노드로 이동
      "end"      → evaluate 노드로 이동 (검증 건너뜀)

    50자 미만이면 너무 짧은 답변으로 판단해 검증을 거칩니다.

    add_conditional_edges(
        "answer",
        should_validate,                      ← 이 함수
        {"validate": "validate", "end": "evaluate"}
    )
    """
    answer = state.get("answer", "")
    if len(answer) < 50:
        return "validate"
    return "end"
