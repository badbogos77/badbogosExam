"""
[학습] app/core/langgraph/nodes/validator.py — 퀴즈 문제 검증과 조건부 엣지 함수

LangGraph에서 조건부 엣지(conditional edge)란 다음 노드를 동적으로 결정하는 함수입니다.
일반 노드: state → 업데이트된 state 반환
조건부 엣지 함수: state → 다음 노드 이름(문자열) 반환

사용 위치 (Quiz Generator):
  - split_batches / filter_questions: 문제 생성 노드가 사용하는 함수
  - next_quiz_step                  : 조건부 엣지 함수 (계속 생성할지 결정)
"""

import math
import re

BATCH_SIZE = 5               # LLM 호출 한 번에 만드는 최대 문제 수
MAX_ATTEMPTS_PER_BATCH = 3   # 묶음마다 최초 1회 + 재시도 2회
MIN_RATIO = 0.8              # 요청 수의 이 비율 이상이면 결과를 돌려줍니다


def split_batches(count: int) -> list:
    """요청 문제 수를 BATCH_SIZE 이하의 비슷한 크기로 나눕니다. 예) 7 → [4, 3]"""
    batches = math.ceil(count / BATCH_SIZE)
    size, extra = divmod(count, batches)
    return [size + (i < extra) for i in range(batches)]


def minimum_required(count: int) -> int:
    return max(1, math.ceil(count * MIN_RATIO))


def _is_consistent(q: dict) -> bool:
    """
    보기 4개가 서로 다르고, correct_answer 가 가리키는 보기가 answer_text 와 같은지 확인합니다.
    번호를 1부터 세는 등 정답 번호가 어긋난 문제를 걸러냅니다.
    """
    options = [str(o).strip() for o in q.get("options") or []]
    answer = q.get("correct_answer")
    return (
        len(options) == 4
        and len(set(options)) == 4
        and type(answer) is int
        and 0 <= answer <= 3
        and options[answer] == str(q.get("answer_text", "")).strip()
    )


def _question_key(text: str) -> str:
    """공백과 기호를 무시하고 같은 문제인지 비교하기 위한 키"""
    return re.sub(r"[\W_]+", "", str(text)).lower()


def filter_questions(candidates: list, accepted: list):
    """
    [학습] 새로 생성한 문제 중 유효하고 중복이 아닌 것만 고릅니다.
    answer_text 는 검증에만 쓰고 제거합니다.

    반환: (사용할 문제, 검증 실패 수, 중복 수)
    """
    seen = {_question_key(q["question"]) for q in accepted}
    valid, invalid, duplicate = [], 0, 0
    for q in candidates:
        key = _question_key(q.get("question", ""))
        if not key or not _is_consistent(q):
            invalid += 1
        elif key in seen:
            duplicate += 1
        else:
            seen.add(key)
            valid.append({k: v for k, v in q.items() if k != "answer_text"})
    return valid, invalid, duplicate


def next_quiz_step(state: dict) -> str:
    """
    [학습] 조건부 엣지 함수: 문제를 계속 생성할지 결정합니다.

      "continue" → generate_variations 노드를 다시 실행 (다음 묶음 또는 부족분 재시도)
      "end"      → 종료

    남은 묶음을 모두 성공해도 최소 기준(80%)에 못 미치면 바로 끝내 GPU 낭비를 막습니다.
    """
    pending = state["pending_batches"]
    reachable = len(state["generated_questions"]) + sum(pending)
    if not pending or reachable < minimum_required(state["num_questions"]):
        return "end"
    return "continue"
