from langgraph.graph import StateGraph, END
from typing import TypedDict, List
from app.core.langgraph.nodes.generator import create_question_variations, add_detailed_explanations
from app.core.langgraph.nodes.validator import validate_questions, quality_check
from app.services.llm_service import LLMService
from app.services.pdf_service import search_exam_content
from langchain_core.messages import HumanMessage

_svc = LLMService()


class QuizGeneratorState(TypedDict):
    subject: str
    chapter: str
    difficulty: str
    num_questions: int
    base_questions: List[dict]
    generated_questions: List[dict]
    pdf_context: str
    pdf_sources: List[dict]
    session_token: str


async def retrieve_pdf_context(state: dict) -> dict:
    """PDF 기출문제에서 관련 내용 추출 (Tavily 웹검색 대체)"""
    result = search_exam_content(state["subject"], state["chapter"])
    return {
        **state,
        "pdf_context": result["context"],
        "pdf_sources": result["sources"],
    }


async def analyze_question_patterns(state: dict) -> dict:
    llm = _svc.get_llm(state["session_token"])
    pdf_context = state.get("pdf_context", "")
    sources = state.get("pdf_sources", [])
    sources_text = ", ".join(s["label"] for s in sources[:5]) or "기출문제"
    excerpt = pdf_context[:4000] if pdf_context else "기출 자료 없음"
    prompt = (
        f"정보처리감리사 '{state['subject']}' 과목 '{state['chapter']}' 챕터의 "
        f"기출문제 참고 자료 (출처: {sources_text}):\n\n{excerpt}\n\n"
        f"위 기출 자료를 바탕으로 자주 출제되는 유형을 3가지 간략히 설명하세요."
    )
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    return {**state, "base_questions": [{"pattern": response.content}]}


def create_quiz_generator():
    wf = StateGraph(QuizGeneratorState)
    wf.add_node("pdf_retrieve",      retrieve_pdf_context)
    wf.add_node("analyze_patterns",  analyze_question_patterns)
    wf.add_node("generate_variations", create_question_variations)
    wf.add_node("validate_quality",  validate_questions)
    wf.add_node("add_explanations",  add_detailed_explanations)
    wf.set_entry_point("pdf_retrieve")
    wf.add_edge("pdf_retrieve",      "analyze_patterns")
    wf.add_edge("analyze_patterns",  "generate_variations")
    wf.add_edge("generate_variations", "validate_quality")
    wf.add_conditional_edges(
        "validate_quality",
        quality_check,
        {"pass": "add_explanations", "retry": "generate_variations"},
    )
    wf.add_edge("add_explanations", END)
    return wf.compile()
