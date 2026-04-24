"""
[학습] app/core/langgraph/workflows/qa_agent.py — QA Agent 워크플로우 정의

LangGraph StateGraph를 사용해 QA(질문-답변) 파이프라인을 구성합니다.
각 노드는 비동기 함수이고, 조건부 엣지로 분기합니다.

워크플로우 흐름도:
  retrieve → think → answer ─┬─[짧은 답변]→ validate → evaluate → END
                              └─[충분한 답변]────────────→ evaluate → END

TypedDict 사용 이유:
  Python의 일반 dict는 타입 검사가 없어 필드 오타를 놓칠 수 있습니다.
  TypedDict = 런타임 성능을 유지하면서 정적 타입 힌트를 제공합니다.

StateGraph 핵심 메서드:
  .add_node(이름, 함수)         → 노드 등록
  .set_entry_point(이름)        → 진입 노드 설정
  .add_edge(A, B)               → A → B 고정 연결
  .add_conditional_edges(A, fn, map) → A → fn(state)의 반환값에 따라 분기
  .compile()                    → 실행 가능한 그래프로 컴파일
"""

from langgraph.graph import StateGraph, END
from typing import TypedDict, List, Any, Optional
from app.core.langgraph.nodes.retriever import (
    retrieve_with_tavily,
    reasoning_step,
    generate_answer,
)
from app.core.langgraph.nodes.validator import validate_answer, should_validate
from app.core.langgraph.nodes.evaluator import evaluate_qa_response


class QAState(TypedDict):
    """
    [학습] QA Agent의 상태(State) 타입 정의

    StateGraph는 이 TypedDict 구조로 상태를 관리합니다.
    각 노드 함수는 이 상태를 받아 수정된 딕셔너리를 반환합니다.

    필드 설명:
      question     : 사용자 질문 (입력, 변경 없음)
      context      : 웹 검색 컨텍스트 (retrieve 노드에서 채워짐)
      search_results: 원본 검색 결과 (출처 URL 추출용)
      confidence   : Tavily 검색 신뢰도 딕셔너리
      evaluation   : 할루시네이션 + 관련성 평가 결과
      thinking     : 사전 추론 내용 (reasoning_step에서 채워짐)
      answer       : 최종 답변 (generate_answer에서 채워짐)
      sources      : 출처 URL 목록
      session_token: API Key 세션 토큰
    """
    question: str
    context: List[str]
    search_results: List[Any]
    confidence: dict
    evaluation: dict
    thinking: str
    answer: str
    sources: List[str]
    session_token: str


def create_qa_agent():
    """
    [학습] QA Agent 그래프를 생성하고 컴파일합니다.

    노드 등록 순서:
      1. retrieve   : Tavily 웹 검색 (retriever.py)
      2. think      : 사전 추론 (retriever.py)
      3. answer     : 최종 답변 생성 (retriever.py)
      4. validate   : 짧은 답변 보완 (validator.py)
      5. evaluate   : 품질 평가 (evaluator.py)

    조건부 엣지:
      answer 노드 후 should_validate() 함수의 반환값에 따라 분기:
        "validate" → validate 노드
        "end"      → evaluate 노드 (검증 건너뜀)
    """
    wf = StateGraph(QAState)

    # 노드 등록
    wf.add_node("retrieve", retrieve_with_tavily)
    wf.add_node("think",    reasoning_step)
    wf.add_node("answer",   generate_answer)
    wf.add_node("validate", validate_answer)
    wf.add_node("evaluate", evaluate_qa_response)

    # 시작 노드 설정
    wf.set_entry_point("retrieve")

    # 고정 엣지 (항상 이 순서로 실행)
    wf.add_edge("retrieve", "think")
    wf.add_edge("think",    "answer")

    # [학습] 조건부 엣지: answer 완료 후 should_validate() 결과에 따라 분기
    wf.add_conditional_edges(
        "answer",
        should_validate,                              # 판단 함수
        {"validate": "validate", "end": "evaluate"},  # 반환값 → 다음 노드 매핑
    )
    wf.add_edge("validate", "evaluate")  # validate를 거쳤으면 evaluate로
    wf.add_edge("evaluate", END)         # END는 langgraph의 종료 특수 노드

    return wf.compile()
