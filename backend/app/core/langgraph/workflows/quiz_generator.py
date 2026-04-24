"""
[학습] app/core/langgraph/workflows/quiz_generator.py — Quiz Generator 워크플로우

PDF 기출문제를 기반으로 4지선다 시험 문제를 생성하는 LangGraph 워크플로우입니다.

워크플로우 흐름도:
  pdf_retrieve → analyze_patterns → generate_variations → validate_quality
                                              ↑                    │
                                              └──[retry: 80% 미달]─┤
                                                                    └─[pass: 80% 이상]→ add_explanations → END

핵심 설계:
  - Tavily 웹 검색 대신 로컬 PDF를 사용 (오프라인, API 비용 절감)
  - 기출 패턴 분석 후 변형 문제 생성 (단순 복사 아님)
  - 80% 품질 기준을 통과해야 해설 보강으로 진행
  - 조건부 엣지로 품질 미달 시 재생성 루프 구현
"""

from langgraph.graph import StateGraph, END
from typing import TypedDict, List
from app.core.langgraph.nodes.generator import create_question_variations, add_detailed_explanations
from app.core.langgraph.nodes.validator import validate_questions, quality_check
from app.services.llm_service import LLMService
from app.services.pdf_service import search_exam_content
from langchain_core.messages import HumanMessage

_svc = LLMService()


class QuizGeneratorState(TypedDict):
    """
    [학습] Quiz Generator의 상태(State) 타입 정의

    subject      : 과목 ID (예: "audit", "db")
    chapter      : 챕터명 (예: "감리 법제도 구조")
    difficulty   : 난이도 ("easy"/"medium"/"hard")
    num_questions: 요청한 문제 수
    base_questions: 기출 패턴 분석 결과 (analyze_patterns에서 채워짐)
    generated_questions: LLM이 생성한 문제 목록 (최종 결과)
    pdf_context  : PDF에서 추출한 관련 텍스트 (retrieve에서 채워짐)
    pdf_sources  : PDF 출처 정보 목록 (연도, 회차 등)
    session_token: API Key 세션 토큰
    """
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
    """
    [학습] PDF 기출문제에서 관련 내용을 추출하는 노드

    search_exam_content() = pdf_service.py의 키워드 검색 함수
    subject + chapter → 키워드 추출 → PDF 청크 점수화 → 상위 청크 반환

    웹 검색 대비 장점: 오프라인 가능, API 비용 없음, 실제 기출 내용 보장
    """
    result = search_exam_content(state["subject"], state["chapter"])
    return {
        **state,
        "pdf_context": result["context"],
        "pdf_sources": result["sources"],
    }


async def analyze_question_patterns(state: dict) -> dict:
    """
    [학습] 기출 PDF 내용에서 자주 출제되는 유형 3가지를 분석하는 노드

    pdf_context를 4000자로 제한합니다.
    (이전에는 1200자였으나, 기출 컨텍스트가 부족해 품질이 낮아 4000자로 상향)

    분석 결과는 base_questions에 저장되고 create_question_variations에서 참조합니다.
    """
    llm = _svc.get_llm(state["session_token"])
    pdf_context = state.get("pdf_context", "")
    sources = state.get("pdf_sources", [])
    sources_text = ", ".join(s["label"] for s in sources[:5]) or "기출문제"
    excerpt = pdf_context[:4000] if pdf_context else "기출 자료 없음"   # 4000자 제한
    prompt = (
        f"정보처리감리사 '{state['subject']}' 과목 '{state['chapter']}' 챕터의 "
        f"기출문제 참고 자료 (출처: {sources_text}):\n\n{excerpt}\n\n"
        f"위 기출 자료를 바탕으로 자주 출제되는 유형을 3가지 간략히 설명하세요."
    )
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    # base_questions에 패턴 분석 결과 저장 (딕셔너리로 래핑)
    return {**state, "base_questions": [{"pattern": response.content}]}


def create_quiz_generator():
    """
    [학습] Quiz Generator 그래프를 생성하고 컴파일합니다.

    노드 실행 순서:
      pdf_retrieve → analyze_patterns → generate_variations → validate_quality
                                                                    │
                                                      ┌─[pass]→ add_explanations → END
                                                      └─[retry]→ generate_variations (재시도)

    조건부 엣지 (quality_check):
      validate_quality 노드 후 quality_check()가 "pass"/"retry" 중 하나를 반환합니다.
      "retry" 시 generate_variations를 다시 실행합니다.

    주의: 재시도가 무한히 반복될 수 있습니다.
    실제 배포 환경에서는 최대 재시도 횟수를 state에 추가해 제한하는 것이 좋습니다.
    """
    wf = StateGraph(QuizGeneratorState)

    # 노드 등록
    wf.add_node("pdf_retrieve",        retrieve_pdf_context)
    wf.add_node("analyze_patterns",    analyze_question_patterns)
    wf.add_node("generate_variations", create_question_variations)
    wf.add_node("validate_quality",    validate_questions)
    wf.add_node("add_explanations",    add_detailed_explanations)

    wf.set_entry_point("pdf_retrieve")

    # 고정 엣지
    wf.add_edge("pdf_retrieve",      "analyze_patterns")
    wf.add_edge("analyze_patterns",  "generate_variations")
    wf.add_edge("generate_variations", "validate_quality")

    # [학습] 조건부 엣지: quality_check 결과에 따라 재시도 or 완료
    wf.add_conditional_edges(
        "validate_quality",
        quality_check,                                           # 판단 함수
        {"pass": "add_explanations", "retry": "generate_variations"},
    )
    wf.add_edge("add_explanations", END)

    return wf.compile()
