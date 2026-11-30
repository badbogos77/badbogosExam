"""
[학습] app/core/langgraph/nodes/generator.py — 문제/예시 생성 노드

Study Organizer의 예시 생성과 Quiz Generator의 문제 생성·해설 보강을 담당합니다.

노드 목록:
  - add_practice_examples    : Study Organizer용 예시 문제 3개 생성
  - create_question_variations : Quiz Generator용 4지선다 문제 생성
  - add_detailed_explanations  : 생성된 문제의 해설 심층 보강

구조화 출력:
  문제와 예시는 llm_schemas.py 의 스키마를 format 으로 지정해 JSON 객체로 받습니다.
"""

from app.services.llm_service import LLMService
from app.core.prompts.study_prompts import EXAMPLES_PROMPT
from app.core.prompts.quiz_prompts import QUIZ_GENERATION_PROMPT, EXPLANATION_PROMPT, SUBJECT_EXAM_STYLE
from app.models.llm_schemas import ExampleSet, quiz_batch
from app.services.structured_output import LLMOutputError, invoke_structured
from langchain_core.messages import HumanMessage
import json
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
        subject=state["subject"],
    )
    try:
        result = await invoke_structured(llm, ExampleSet, prompt)
    except LLMOutputError as e:
        logger.warning("[Study] 예시 문제 생성 실패: %s", e)
        return {**state, "examples": []}
    return {**state, "examples": [example.model_dump() for example in result.examples]}


async def create_question_variations(state: dict) -> dict:
    """
    [학습] Quiz Generator 노드: 4지선다 변형 문제를 생성합니다.

    SUBJECT_EXAM_STYLE[subject_key] → 과목별 출제 특성을 프롬프트에 주입합니다.
    예) "audit" → "1과목(감리)은 법령·지침 조문 암기..."
    이를 통해 LLM이 과목 특성에 맞는 문제를 생성합니다.

    id, difficulty, chapter 는 모델에게 맡기지 않고 서버가 요청값으로 지정합니다.
    형식 오류면 빈 목록을 넘겨 validate_questions → quality_check 가 재시도를 결정합니다.
    """
    schema = quiz_batch(state["num_questions"])
    llm = _svc.get_llm(temperature=0.3, schema=schema)
    subject_key = state["subject"]
    # 과목별 출제 특성 (없는 과목이면 기본 안내문 사용)
    subject_exam_style = SUBJECT_EXAM_STYLE.get(subject_key, "정보처리감리사 시험 스타일로 출제하세요.")
    chapter = state["chapter"] or "전체"
    prompt = QUIZ_GENERATION_PROMPT.format(
        subject=state["subject"],
        chapter=chapter,
        difficulty=state["difficulty"],
        num_questions=state["num_questions"],
        pdf_context=state.get("pdf_context", "기출 자료를 불러오지 못했습니다."),
        subject_exam_style=subject_exam_style,
    )
    try:
        result = await invoke_structured(llm, schema, prompt)
    except LLMOutputError as e:
        logger.warning("[Quiz] 문제 생성 실패: %s", e)
        return {**state, "generated_questions": []}
    questions = [
        {
            "id": f"Q{i}_{uuid.uuid4().hex[:6]}",
            **item.model_dump(),
            "difficulty": state["difficulty"],
            "chapter": chapter,
            "tags": [],
        }
        for i, item in enumerate(result.questions, 1)
    ]
    return {**state, "generated_questions": questions}


async def add_detailed_explanations(state: dict) -> dict:
    """
    [학습] Quiz Generator 노드: 생성된 문제의 해설을 LLM으로 심층 보강합니다.

    create_question_variations가 생성한 기본 해설에 더해:
    - 정답이 왜 맞는지
    - 각 오답이 왜 틀렸는지
    - 관련 핵심 개념 보충
    - 기출 출제 포인트 등을 추가합니다.

    LLM 응답 형식: [{"id": "Q1", "explanation": "..."}, ...]
    id_map: id → 해설 딕셔너리로 변환해 O(1) 접근합니다.
    원본 문제에 해설을 in-place로 업데이트합니다.
    실패 시 기존 해설을 유지합니다 (무조건 성공 반환).
    """
    questions = state.get("generated_questions", [])
    if not questions:
        return state

    llm = _svc.get_llm()
    questions_json = json.dumps(questions, ensure_ascii=False, indent=2)
    prompt = EXPLANATION_PROMPT.format(questions=questions_json)
    response = await llm.ainvoke([HumanMessage(content=prompt)])

    try:
        start = response.content.find("[")
        end = response.content.rfind("]") + 1
        if start != -1 and end > start:
            enriched = json.loads(response.content[start:end])
            # [학습] id를 키로 하는 딕셔너리 생성 (빠른 검색을 위해)
            id_map = {item["id"]: item for item in enriched if "id" in item}
            # 각 문제를 찾아 해설을 덮어씁니다
            for q in questions:
                if q.get("id") in id_map and id_map[q["id"]].get("explanation"):
                    q["explanation"] = id_map[q["id"]]["explanation"]
    except Exception:
        pass  # 파싱 실패 시 기존 해설 유지

    return {**state, "generated_questions": questions}
