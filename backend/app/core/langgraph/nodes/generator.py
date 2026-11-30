"""
[학습] app/core/langgraph/nodes/generator.py — 문제/예시 생성 노드

Study Organizer의 예시 생성과 Quiz Generator의 문제 생성을 담당합니다.

노드 목록:
  - add_practice_examples    : Study Organizer용 예시 문제 3개 생성
  - create_question_variations : Quiz Generator용 4지선다 문제 한 묶음 생성 (해설 포함)

구조화 출력:
  문제와 예시는 llm_schemas.py 의 스키마를 format 으로 지정해 JSON 객체로 받습니다.
"""

from app.services.llm_service import LLMService
from app.core.prompts.study_prompts import EXAMPLES_PROMPT
from app.core.prompts.quiz_prompts import QUIZ_GENERATION_PROMPT, SUBJECT_EXAM_STYLE
from app.core.langgraph.nodes.validator import MAX_ATTEMPTS_PER_BATCH, filter_questions
from app.core.subjects import subject_name
from app.models.llm_schemas import ExampleSet, quiz_batch
from app.services.structured_output import LLMOutputError, invoke_structured
from langchain_core.messages import HumanMessage
import logging
import uuid

_svc = LLMService()
logger = logging.getLogger(__name__)


async def add_practice_examples(state: dict) -> dict:
    """
    [학습] Study Organizer 노드: 핵심 개념 기반 예시 문제 3개를 생성합니다.

    state["key_concepts"][:5] → 최대 5개 개념만 사용 (프롬프트 길이 제한)
    예시는 부가 정보이므로, 생성에 실패하면 빈 목록으로 학습자료를 계속 만듭니다.
    """
    llm = _svc.get_llm(temperature=0.3, schema=ExampleSet)
    prompt = EXAMPLES_PROMPT.format(
        concepts=", ".join(state["key_concepts"][:5]),  # 상위 5개 개념만 사용
        subject=subject_name(state["subject"]),
    )
    try:
        result = await invoke_structured(llm, ExampleSet, prompt)
    except LLMOutputError as e:
        logger.warning("[Study] 예시 문제 생성 실패: %s", e)
        return {**state, "examples": []}
    return {**state, "examples": [example.model_dump() for example in result.examples]}


def _avoid_section(questions: list) -> str:
    """이미 만든 문제를 알려 중복 생성을 줄입니다."""
    if not questions:
        return ""
    listed = "\n".join(f"- {q['question'][:80]}" for q in questions[-20:])
    return f"\n아래 문제는 이미 만들었습니다. 같은 내용을 묻지 말고 다른 개념을 출제하세요:\n{listed}\n"


async def create_question_variations(state: dict) -> dict:
    """
    [학습] Quiz Generator 노드: LLM을 한 번 호출해 현재 묶음의 4지선다 문제를 만듭니다.

    SUBJECT_EXAM_STYLE[subject_key] → 과목별 출제 특성을 프롬프트에 주입합니다.
    예) "audit" → "1과목(감리)은 법령·지침 조문 암기..."

    pending_batches[0] 은 현재 묶음에서 더 필요한 문제 수입니다.
    부족하면 부족한 수만 다시 요청하고, MAX_ATTEMPTS_PER_BATCH 회를 시도하면 다음 묶음으로 넘어갑니다.
    id, difficulty, chapter 는 모델에게 맡기지 않고 서버가 지정합니다.
    Ollama 연결 실패·시간 초과는 재시도하지 않고 그대로 전달합니다.
    """
    need = state["pending_batches"][0]
    accepted = state["generated_questions"]
    schema = quiz_batch(need)
    llm = _svc.get_llm(temperature=0.3, schema=schema)
    subject_key = state["subject"]
    # 과목별 출제 특성 (없는 과목이면 기본 안내문 사용)
    subject_exam_style = SUBJECT_EXAM_STYLE.get(subject_key, "정보처리감리사 시험 스타일로 출제하세요.")
    chapter = state["chapter"] or "전체"
    prompt = QUIZ_GENERATION_PROMPT.format(
        subject=subject_name(state["subject"]),
        chapter=chapter,
        difficulty=state["difficulty"],
        num_questions=need,
        pdf_context=state.get("pdf_context") or "관련 기출 자료를 찾지 못했습니다.",
        subject_exam_style=subject_exam_style,
        avoid_section=_avoid_section(accepted),
    )
    reason = ""
    try:
        result = await invoke_structured(llm, schema, prompt)
        candidates = [item.model_dump() for item in result.questions]
    except LLMOutputError as e:
        candidates, reason = [], str(e)

    valid, invalid, duplicate = filter_questions(candidates, accepted)
    if invalid or duplicate:
        reason = f"정답 검증 실패 {invalid}건, 중복 {duplicate}건"
    new_questions = [
        {
            "id": f"Q{i}_{uuid.uuid4().hex[:6]}",
            **question,
            "difficulty": state["difficulty"],
            "chapter": chapter,
            "tags": [],
        }
        for i, question in enumerate(valid[:need], len(accepted) + 1)
    ]

    need -= len(new_questions)
    attempts = state["batch_attempts"] + 1
    rest = state["pending_batches"][1:]
    if need > 0 and attempts < MAX_ATTEMPTS_PER_BATCH:
        pending = [need] + rest        # 부족분만 다시 시도
    else:
        pending, attempts = rest, 0    # 다음 묶음으로
    if reason:
        logger.warning("[Quiz] 문제 생성 부족 (남은 %d문제): %s", need, reason)

    return {
        **state,
        "generated_questions": accepted + new_questions,
        "pending_batches": pending,
        "batch_attempts": attempts,
        "failure_reason": reason or state["failure_reason"],
    }
