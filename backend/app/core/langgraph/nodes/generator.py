"""
[학습] app/core/langgraph/nodes/generator.py — 문제/예시 생성 노드

Study Organizer의 예시 생성과 Quiz Generator의 문제 생성·해설 보강을 담당합니다.

노드 목록:
  - add_practice_examples    : Study Organizer용 예시 문제 3개 생성
  - create_question_variations : Quiz Generator용 4지선다 문제 생성
  - add_detailed_explanations  : 생성된 문제의 해설 심층 보강

JSON 파싱 패턴:
  LLM 응답에서 [ ] 사이의 JSON 배열을 추출합니다.
  start = response.find("[")
  end   = response.rfind("]") + 1
  json.loads(response[start:end])
  → LLM이 앞뒤 설명 텍스트를 추가해도 JSON만 파싱합니다.
"""

from app.services.llm_service import LLMService
from app.core.prompts.study_prompts import EXAMPLES_PROMPT
from app.core.prompts.quiz_prompts import QUIZ_GENERATION_PROMPT, EXPLANATION_PROMPT, SUBJECT_EXAM_STYLE
from langchain_core.messages import HumanMessage
import json
import uuid

_svc = LLMService()


async def add_practice_examples(state: dict) -> dict:
    """
    [학습] Study Organizer 노드: 핵심 개념 기반 예시 문제 3개를 생성합니다.

    state["key_concepts"][:5] → 최대 5개 개념만 사용 (프롬프트 길이 제한)
    LLM 응답은 JSON 배열 형식이어야 합니다:
      [{"question": "...", "answer": "..."}, ...]

    파싱 실패 시 빈 리스트를 반환합니다 (예외를 전파하지 않음).
    """
    llm = _svc.get_llm(state["session_token"])
    prompt = EXAMPLES_PROMPT.format(
        concepts=", ".join(state["key_concepts"][:5]),  # 상위 5개 개념만 사용
        subject=state["subject"],
    )
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    examples = []
    try:
        # [학습] JSON 배열 추출 패턴
        start = response.content.find("[")
        end = response.content.rfind("]") + 1
        if start != -1 and end > start:
            examples = json.loads(response.content[start:end])
    except Exception:
        pass   # 파싱 실패 시 빈 예시 목록으로 계속 진행
    return {**state, "examples": examples}


async def create_question_variations(state: dict) -> dict:
    """
    [학습] Quiz Generator 노드: 4지선다 변형 문제를 생성합니다.

    SUBJECT_EXAM_STYLE[subject_key] → 과목별 출제 특성을 프롬프트에 주입합니다.
    예) "audit" → "1과목(감리)은 법령·지침 조문 암기..."
    이를 통해 LLM이 과목 특성에 맞는 문제를 생성합니다.

    pdf_context: 기출 PDF에서 추출한 관련 텍스트 (analyze_question_patterns 노드에서 수집)

    생성된 문제 파싱:
      - JSON 배열 형식 추출
      - id가 없는 문제에는 Q{i+1}_{uuid} 형태로 ID를 자동 부여합니다

    _fallback_questions: LLM 파싱 실패 시 최소한의 더미 문제를 반환합니다.
    """
    llm = _svc.get_llm(state["session_token"])
    subject_key = state["subject"]
    # 과목별 출제 특성 (없는 과목이면 기본 안내문 사용)
    subject_exam_style = SUBJECT_EXAM_STYLE.get(subject_key, "정보처리감리사 시험 스타일로 출제하세요.")
    prompt = QUIZ_GENERATION_PROMPT.format(
        subject=state["subject"],
        chapter=state["chapter"] or "전체",
        difficulty=state["difficulty"],
        num_questions=state["num_questions"],
        pdf_context=state.get("pdf_context", "기출 자료를 불러오지 못했습니다."),
        subject_exam_style=subject_exam_style,
    )
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    questions = []
    try:
        start = response.content.find("[")
        end = response.content.rfind("]") + 1
        if start != -1 and end > start:
            questions = json.loads(response.content[start:end])
            # ID가 없는 문제에 자동 ID 부여
            for i, q in enumerate(questions):
                if "id" not in q:
                    q["id"] = f"Q{i+1}_{uuid.uuid4().hex[:6]}"
    except Exception:
        questions = _fallback_questions(state)   # 파싱 실패 시 더미 문제 반환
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

    llm = _svc.get_llm(state["session_token"])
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


def _fallback_questions(state: dict) -> list:
    """
    [학습] LLM 파싱 실패 시 반환하는 더미 문제 목록

    min(state["num_questions"], 3) → 최대 3개만 생성 (사용자 요청이 많아도 3개)
    실제 시험 준비에는 도움이 안 되므로 "API Key를 확인하세요" 메시지를 포함합니다.
    """
    return [
        {
            "id": f"Q{i+1}",
            "question": f"{state['subject']} 관련 문제 {i+1}",
            "options": ["보기 A", "보기 B", "보기 C", "보기 D"],
            "correct_answer": 0,
            "explanation": "AI가 문제를 생성하지 못했습니다. API Key를 확인하세요.",
            "difficulty": state["difficulty"],
            "chapter": state["chapter"],
            "tags": [],
        }
        for i in range(min(state["num_questions"], 3))
    ]
