"""
[학습] app/core/langgraph/nodes/retriever.py — QA Agent의 검색·추론·답변 노드

LangGraph QA Agent 워크플로우에서 사용되는 3개 노드 함수입니다.
각 노드는 state 딕셔너리를 받아 처리하고 업데이트된 state를 반환합니다.

노드 실행 순서 (qa_agent.py에 정의된 그래프):
  retrieve_with_tavily → reasoning_step → generate_answer → [validate/evaluate]

LangGraph 노드 함수 규칙:
  - 입력: state (딕셔너리 또는 TypedDict)
  - 출력: {**state, 업데이트할_키: 새로운_값} 형태
  - {**state, ...} 패턴: 기존 state를 보존하면서 특정 키만 업데이트합니다
"""

from app.services.llm_service import LLMService
from app.services.tavily_service import tavily
from langchain_core.messages import SystemMessage, HumanMessage

# [학습] 모듈 수준 싱글톤 — 노드가 호출될 때마다 새 인스턴스를 만들지 않습니다
_svc = LLMService()


async def retrieve_with_tavily(state: dict) -> dict:
    """
    [학습] 노드 1: Tavily 웹 검색으로 컨텍스트를 수집합니다.

    검색 쿼리에 "정보처리감리사"를 추가해 시험 관련 결과를 우선합니다.
    search_depth="advanced" → 더 깊은 검색 (단순 제목만이 아닌 본문 내용까지)

    state 업데이트:
      context = 검색된 텍스트 컨텍스트 (리스트)
      search_results = 원본 검색 결과 (출처 목록 생성에 사용)
      confidence = Tavily 신뢰도 딕셔너리
    """
    question = state.get("question", "")
    query = f"{question} 정보처리감리사"

    search = await tavily.search(query, max_results=5, search_depth="advanced")
    # search["context"]가 있으면 그것을, 없으면 기본 컨텍스트를 사용합니다
    context = [search["context"]] if search["context"] else [
        "정보처리감리사 시험 관련 지식 베이스",
        f"질문: {question}",
    ]
    return {
        **state,
        "context": context,
        "search_results": search["results"],
        "confidence": search["confidence"],
    }


async def reasoning_step(state: dict) -> dict:
    """
    [학습] 노드 2: 검색 결과를 바탕으로 사전 추론(Think)을 수행합니다.

    답변을 바로 생성하기 전에 핵심 개념을 먼저 정리합니다.
    이는 Chain-of-Thought(CoT) 프롬프팅 전략입니다.
    think 태그로 LangSmith에서 이 단계를 구분할 수 있습니다.

    context_snippet = 검색 결과 첫 번째 항목의 앞 800자
    (너무 긴 컨텍스트는 LLM 성능을 오히려 저하시킬 수 있음)
    """
    llm = _svc.get_llm(
        state["session_token"],
        run_name="사전 추론",
        tags=["qa", "think"],
    )
    context_snippet = state.get("context", [""])[0][:800]
    prompt = (
        f"다음 검색 컨텍스트를 참고하여 질문에 답하기 전에 핵심 개념을 정리하세요.\n\n"
        f"[검색 컨텍스트]\n{context_snippet}\n\n"
        f"[질문] {state['question']}"
    )
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    return {**state, "thinking": response.content}


async def generate_answer(state: dict) -> dict:
    """
    [학습] 노드 3: 검색 결과와 사전 추론을 결합해 최종 답변을 생성합니다.

    SystemMessage: LLM의 역할과 행동 방침을 지정합니다.
    HumanMessage: 실제 질문과 참고 자료를 포함합니다.

    검색 결과 컨텍스트("\n\n".join)와 사전 추론(thinking)을 함께 제공해
    더 정확하고 체계적인 답변이 생성되도록 합니다.

    sources: 검색 결과에서 URL이 있는 것만 포함 (URL 없는 결과는 제외)
    fallback: 검색 결과가 없으면 "정보처리감리사 기출문제 DB"를 출처로 사용합니다.
    """
    llm = _svc.get_llm(
        state["session_token"],
        run_name="답변 생성",
        tags=["qa", "answer"],
    )
    system = (
        "당신은 정보처리감리사 시험 전문가입니다. "
        "웹 검색으로 수집한 최신 정보와 당신의 지식을 결합하여 "
        "정확하고 체계적인 답변을 마크다운 형식으로 제공하세요."
    )
    # [학습] "\n\n".join() = 컨텍스트 항목들을 빈 줄로 구분해 연결합니다
    context = "\n\n".join(state.get("context", []))
    thinking = state.get("thinking", "")
    prompt = (
        f"## 검색된 참고 자료\n\n{context}\n\n"
        f"## 사전 추론\n\n{thinking}\n\n"
        f"## 질문\n\n{state['question']}\n\n"
        "위 자료를 기반으로 정확한 답변을 작성하세요. "
        "검색 출처를 인용할 때는 [출처 N] 형식을 사용하세요."
    )
    response = await llm.ainvoke([
        SystemMessage(content=system),
        HumanMessage(content=prompt),
    ])

    # [학습] 리스트 컴프리헨션으로 URL이 있는 검색 결과만 출처로 포함
    sources = [
        f"{r.get('title', '')} ({r.get('url', '')})"
        for r in state.get("search_results", [])[:5]
        if r.get("url")    # URL이 없는 결과는 제외
    ] or ["정보처리감리사 기출문제 DB"]   # or = 결과가 빈 리스트이면 기본값 사용

    return {**state, "answer": response.content, "sources": sources}
