"""
[학습] app/core/langgraph/nodes/validator.py — 품질 검증 노드 및 조건부 엣지 함수

LangGraph에서 조건부 엣지(conditional edge)란 다음 노드를 동적으로 결정하는 함수입니다.
일반 노드: state → 업데이트된 state 반환
조건부 엣지 함수: state → 다음 노드 이름(문자열) 반환

사용 위치 (Quiz Generator):
  - validate_questions: 일반 노드 (state 변환)
  - quality_check     : 조건부 엣지 함수 (경로 결정)
"""

# TEMP(2단계에서 교체): GPU 과점유를 막기 위한 생성 시도 상한 (최초 1회 + 재시도 2회)
MAX_QUIZ_ATTEMPTS = 3


async def validate_questions(state: dict) -> dict:
    """
    [학습] Quiz Generator 노드: 생성된 문제의 형식을 검증합니다.

    유효한 문제 조건:
      1. question 필드가 존재하고 비어있지 않을 것
      2. options 리스트가 정확히 4개일 것
      3. correct_answer가 정수(int)일 것

    조건을 충족하지 못한 문제는 필터링합니다.
    attempts는 생성 시도 횟수이며 이 노드를 지날 때마다 1씩 늘어납니다.
    """
    questions = state.get("generated_questions", [])
    valid = [
        q for q in questions
        if q.get("question")                        # 문제 내용 존재
        and len(q.get("options", [])) == 4          # 보기 정확히 4개
        and isinstance(q.get("correct_answer"), int) # 정답이 정수
    ]
    return {**state, "generated_questions": valid, "attempts": state.get("attempts", 0) + 1}


def quality_check(state: dict) -> str:
    """
    [학습] 조건부 엣지 함수: 퀴즈 품질 기준을 확인해 경로를 결정합니다.

    반환값이 노드 이름으로 사용됩니다:
      "pass"  → add_explanations 노드로 이동 (완료)
      "retry" → generate_variations 노드로 재시도

    80% 기준 (int(required * 0.8)):
      10문제 요청 → 8개 이상이면 통과
      이전에는 50% 기준이었으나, 품질 향상을 위해 80%로 상향 조정했습니다.

    TEMP(2단계에서 교체): MAX_QUIZ_ATTEMPTS 회를 시도하면 기준에 못 미쳐도
    "pass"를 반환합니다. 유효한 문제가 0개인 경우는 quiz 라우트가 오류로 처리합니다.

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
    if state.get("attempts", 0) >= MAX_QUIZ_ATTEMPTS:
        return "pass"
    return "retry"
