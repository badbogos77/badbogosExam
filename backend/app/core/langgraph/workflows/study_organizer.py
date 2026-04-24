"""
[학습] app/core/langgraph/workflows/study_organizer.py — Study Organizer 워크플로우

PDF 기출문제에서 특정 과목·챕터의 학습자료를 체계적으로 정리하는 LangGraph 워크플로우입니다.

워크플로우 흐름도 (모두 고정 엣지, 분기 없음):
  pdf_retrieve → extract_concepts → organize_content → evaluate_content → generate_summary → add_examples → END

PDF 기반 설계 의도:
  Tavily 웹 검색 대신 로컬 PDF를 사용합니다.
  실제 기출문제 텍스트를 컨텍스트로 제공해 LLM이 출제 경향에 맞는 내용을 생성합니다.
  confidence를 고정값(0.92)으로 설정합니다 (PDF = 실제 기출이라 신뢰도가 높음).

StudyOrganizerState 필드:
  raw_content       : PDF에서 추출된 원본 텍스트 (pdf_retrieve에서 채워짐)
  search_results    : PDF 출처 목록 (title/url 형식, API 호환성 유지)
  pdf_sources       : 상세 PDF 출처 정보 (연도, 회차, 레이블)
  confidence        : 검색 신뢰도 (PDF 기반은 항상 0.92)
  evaluation        : 할루시네이션 + 관련성 평가 결과
  organized_content : 정리된 마크다운 학습 자료 (organize_content에서 채워짐)
  key_concepts      : 핵심 개념 목록 (extract_concepts에서 채워짐)
  examples          : 예시 문제 목록 (add_examples에서 채워짐)
  summary           : 핵심 요약 400자 이내 (generate_summary에서 채워짐)
"""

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
    """Study Organizer의 상태(State) 타입 정의"""
    subject: str
    chapter: str
    raw_content: List[str]
    search_results: List[Any]   # PDF 출처 목록 (title/url 형식 — API 호환성 유지)
    pdf_sources: List[dict]     # 상세 PDF 출처 정보
    confidence: dict
    evaluation: dict
    organized_content: str
    key_concepts: List[str]
    examples: List[dict]
    summary: str
    session_token: str


async def retrieve_pdf_context(state: dict) -> dict:
    """
    [학습] 노드: PDF 기출문제에서 관련 내용을 추출합니다.

    search_exam_content(subject, chapter) → 키워드 기반 PDF 검색
    결과를 두 가지 형태로 변환합니다:
      1. search_results: {"title": ..., "url": ""} 형식 (기존 API 호환)
      2. pdf_sources   : {"year": ..., "label": ...} 형식 (상세 정보)

    confidence 고정 설정:
      score=0.92 (높음) → PDF = 실제 기출문제이므로 신뢰도가 매우 높습니다.
      label에 참조한 시험 개수를 포함해 사용자에게 정보를 제공합니다.

    PDF에서 추출한 컨텍스트는 기존 raw_content 리스트에 추가(append)합니다.
    LangGraphService에서 past_exams를 raw_content로 전달했을 수 있기 때문입니다.
    """
    result = search_exam_content(state["subject"], state["chapter"])
    sources = result["sources"]

    # [학습] 기존 API 형식(title/url)으로 변환 (search_results 필드 호환성 유지)
    search_results = [{"title": s["title"], "url": ""} for s in sources]

    # PDF 기반은 실제 기출이므로 높은 신뢰도를 고정값으로 설정
    confidence = {
        "score": 0.92,
        "level": "high",
        "label": f"🟢 기출문제 기반 ({len(sources)}개 시험 참조)",
        "sources_count": len(sources),
    }

    # [학습] 기존 raw_content에 PDF 컨텍스트를 추가합니다 (덮어쓰지 않음)
    extra = [result["context"]] if result["context"] else []
    return {
        **state,
        "raw_content": state.get("raw_content", []) + extra,
        "search_results": search_results,
        "pdf_sources": sources,
        "confidence": confidence,
    }


def create_study_organizer_graph():
    """
    [학습] Study Organizer 그래프를 생성하고 컴파일합니다.

    이 워크플로우는 모두 고정 엣지(분기 없음)로 구성됩니다.
    조건부 엣지 없이 순서대로 실행되므로 흐름이 단순합니다.

    실행 단계 요약:
      1. pdf_retrieve    : PDF에서 기출 텍스트 추출
      2. extract_concepts: 핵심 개념 10개 이상 추출
      3. organize_content: 구조화된 마크다운 학습자료 생성 (6개 섹션)
      4. evaluate_content: 할루시네이션 + 관련성 품질 평가
      5. generate_summary: 400자 이내 핵심 요약 생성
      6. add_examples    : 예시 문제 3개 생성
    """
    wf = StateGraph(StudyOrganizerState)

    # 노드 등록
    wf.add_node("pdf_retrieve",     retrieve_pdf_context)
    wf.add_node("extract_concepts", extract_key_concepts)
    wf.add_node("organize_content", organize_by_topic)
    wf.add_node("evaluate_content", evaluate_study_content)
    wf.add_node("generate_summary", create_summary)
    wf.add_node("add_examples",     add_practice_examples)

    wf.set_entry_point("pdf_retrieve")

    # [학습] 고정 엣지 체인 (분기 없이 순서대로 실행)
    wf.add_edge("pdf_retrieve",     "extract_concepts")
    wf.add_edge("extract_concepts", "organize_content")
    wf.add_edge("organize_content", "evaluate_content")
    wf.add_edge("evaluate_content", "generate_summary")
    wf.add_edge("generate_summary", "add_examples")
    wf.add_edge("add_examples",     END)

    return wf.compile()
