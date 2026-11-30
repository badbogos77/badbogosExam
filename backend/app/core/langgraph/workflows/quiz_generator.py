"""
[학습] app/core/langgraph/workflows/quiz_generator.py — Quiz Generator 워크플로우

PDF 기출문제를 기반으로 4지선다 시험 문제를 생성하는 LangGraph 워크플로우입니다.

워크플로우 흐름도:
  pdf_retrieve → generate_variations ─┬─[남은 묶음 있음]→ generate_variations
                                      └─[완료 또는 기준 달성 불가]→ END

핵심 설계:
  - 로컬 PDF 검색 사용 (오프라인, 외부 전송 없음)
  - 문제를 5개 이하의 묶음으로 나눠 생성하고, 해설도 함께 만듭니다
  - 묶음마다 최대 2회까지 부족한 수만 다시 생성합니다
"""

import asyncio
from langgraph.graph import StateGraph, END
from typing import TypedDict, List
from app.core.langgraph.nodes.generator import create_question_variations
from app.core.langgraph.nodes.validator import next_quiz_step
from app.services.pdf_service import search_exam_content


class QuizGeneratorState(TypedDict):
    """
    [학습] Quiz Generator의 상태(State) 타입 정의

    subject        : 과목 ID (예: "audit", "db")
    chapter        : 챕터명 (예: "감리 법제도 구조")
    difficulty     : 난이도 ("easy"/"medium"/"hard")
    num_questions  : 요청한 문제 수
    pdf_context    : PDF에서 추출한 관련 텍스트 (retrieve에서 채워짐)
    pdf_sources    : PDF 출처 정보 목록 (연도, 회차 등)
    pending_batches: 아직 만들어야 하는 묶음별 문제 수
    batch_attempts : 현재 묶음의 시도 횟수
    generated_questions: 검증을 통과한 문제 목록 (최종 결과)
    failure_reason : 문제가 부족했던 마지막 원인
    """
    subject: str
    chapter: str
    difficulty: str
    num_questions: int
    pdf_context: str
    pdf_sources: List[dict]
    pending_batches: List[int]
    batch_attempts: int
    generated_questions: List[dict]
    failure_reason: str


async def retrieve_pdf_context(state: dict) -> dict:
    """
    [학습] PDF 기출문제에서 관련 내용을 추출하는 노드

    search_exam_content() = pdf_service.py의 키워드 검색 함수
    subject + chapter → 키워드 추출 → PDF 청크 점수화 → 상위 청크 반환

    챕터가 비어 있으면(전체 챕터) 과목의 챕터 일부를 무작위로 골라 검색합니다.
    """
    result = await asyncio.to_thread(search_exam_content, state["subject"], state["chapter"])
    return {
        **state,
        "pdf_context": result["context"],
        "pdf_sources": result["sources"],
    }


def create_quiz_generator():
    """
    [학습] Quiz Generator 그래프를 생성하고 컴파일합니다.

    조건부 엣지 (next_quiz_step):
      generate_variations 노드를 실행할 때마다 계속할지 결정합니다.
      노드 1회 실행 = LLM 호출 1회입니다.
    """
    wf = StateGraph(QuizGeneratorState)

    # 노드 등록
    wf.add_node("pdf_retrieve",        retrieve_pdf_context)
    wf.add_node("generate_variations", create_question_variations)

    wf.set_entry_point("pdf_retrieve")
    wf.add_edge("pdf_retrieve", "generate_variations")

    # [학습] 조건부 엣지: 남은 묶음이 있으면 반복
    wf.add_conditional_edges(
        "generate_variations",
        next_quiz_step,                                          # 판단 함수
        {"continue": "generate_variations", "end": END},
    )

    return wf.compile()
