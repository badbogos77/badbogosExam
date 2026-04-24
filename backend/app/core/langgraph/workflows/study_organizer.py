from langgraph.graph import StateGraph, END
from typing import TypedDict, List, Any
from app.core.langgraph.nodes.summarizer import (
    extract_key_concepts,
    organize_by_topic,
    create_summary,
)
from app.core.langgraph.nodes.generator import add_practice_examples
from app.core.langgraph.nodes.evaluator import evaluate_study_content
from app.services.pdf_service import search_exam_content


class StudyOrganizerState(TypedDict):
    subject: str
    chapter: str
    raw_content: List[str]
    search_results: List[Any]   # PDF 출처 목록 (title/url 형식 유지)
    pdf_sources: List[dict]     # 상세 PDF 출처 정보
    confidence: dict
    evaluation: dict
    organized_content: str
    key_concepts: List[str]
    examples: List[dict]
    summary: str
    session_token: str


async def retrieve_pdf_context(state: dict) -> dict:
    """PDF 기출문제에서 관련 내용 추출 (Tavily 웹검색 대체)"""
    result = search_exam_content(state["subject"], state["chapter"])
    sources = result["sources"]

    # API 응답 형식 호환성 유지 (title/url)
    search_results = [{"title": s["title"], "url": ""} for s in sources]

    confidence = {
        "score": 0.92,
        "level": "high",
        "label": f"🟢 기출문제 기반 ({len(sources)}개 시험 참조)",
        "sources_count": len(sources),
    }

    extra = [result["context"]] if result["context"] else []
    return {
        **state,
        "raw_content": state.get("raw_content", []) + extra,
        "search_results": search_results,
        "pdf_sources": sources,
        "confidence": confidence,
    }


def create_study_organizer_graph():
    wf = StateGraph(StudyOrganizerState)
    wf.add_node("pdf_retrieve",    retrieve_pdf_context)
    wf.add_node("extract_concepts", extract_key_concepts)
    wf.add_node("organize_content", organize_by_topic)
    wf.add_node("evaluate_content", evaluate_study_content)
    wf.add_node("generate_summary", create_summary)
    wf.add_node("add_examples",     add_practice_examples)
    wf.set_entry_point("pdf_retrieve")
    wf.add_edge("pdf_retrieve",     "extract_concepts")
    wf.add_edge("extract_concepts", "organize_content")
    wf.add_edge("organize_content", "evaluate_content")
    wf.add_edge("evaluate_content", "generate_summary")
    wf.add_edge("generate_summary", "add_examples")
    wf.add_edge("add_examples",     END)
    return wf.compile()
