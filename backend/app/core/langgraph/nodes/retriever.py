from app.services.llm_service import LLMService
from app.services.tavily_service import tavily
from langchain_core.messages import SystemMessage, HumanMessage

_svc = LLMService()


async def retrieve_with_tavily(state: dict) -> dict:
    """Tavily 웹 검색으로 관련 컨텍스트 수집 + 신뢰도 계산"""
    question = state.get("question", "")
    query = f"{question} 정보처리감리사"

    search = await tavily.search(query, max_results=5, search_depth="advanced")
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
    """웹 검색 결과를 바탕으로 사전 추론"""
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
    """웹 검색 결과 + 사전 추론을 바탕으로 최종 답변 생성"""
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

    sources = [
        f"{r.get('title', '')} ({r.get('url', '')})"
        for r in state.get("search_results", [])[:5]
        if r.get("url")
    ] or ["정보처리감리사 기출문제 DB"]

    return {**state, "answer": response.content, "sources": sources}
