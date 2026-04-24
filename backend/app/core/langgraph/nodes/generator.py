from app.services.llm_service import LLMService
from app.core.prompts.study_prompts import EXAMPLES_PROMPT
from app.core.prompts.quiz_prompts import QUIZ_GENERATION_PROMPT, EXPLANATION_PROMPT, SUBJECT_EXAM_STYLE
from langchain_core.messages import HumanMessage
import json
import uuid

_svc = LLMService()


async def add_practice_examples(state: dict) -> dict:
    llm = _svc.get_llm(state["session_token"])
    prompt = EXAMPLES_PROMPT.format(
        concepts=", ".join(state["key_concepts"][:5]),
        subject=state["subject"],
    )
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    examples = []
    try:
        start = response.content.find("[")
        end = response.content.rfind("]") + 1
        if start != -1 and end > start:
            examples = json.loads(response.content[start:end])
    except Exception:
        pass
    return {**state, "examples": examples}


async def create_question_variations(state: dict) -> dict:
    llm = _svc.get_llm(state["session_token"])
    subject_key = state["subject"]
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
            for i, q in enumerate(questions):
                if "id" not in q:
                    q["id"] = f"Q{i+1}_{uuid.uuid4().hex[:6]}"
    except Exception:
        questions = _fallback_questions(state)
    return {**state, "generated_questions": questions}


async def add_detailed_explanations(state: dict) -> dict:
    """각 문제의 해설을 LLM으로 심층 보강"""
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
            id_map = {item["id"]: item for item in enriched if "id" in item}
            for q in questions:
                if q.get("id") in id_map and id_map[q["id"]].get("explanation"):
                    q["explanation"] = id_map[q["id"]]["explanation"]
    except Exception:
        pass  # 실패 시 기존 해설 유지

    return {**state, "generated_questions": questions}


def _fallback_questions(state: dict) -> list:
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
