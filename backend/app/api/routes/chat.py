from fastapi import APIRouter, Header
from fastapi.responses import StreamingResponse
from app.services.llm_service import LLMService
from app.services.tavily_service import tavily
from app.services.evaluation_service import evaluate_response
from app.models.schemas import ChatRequest
from langchain_core.messages import SystemMessage, HumanMessage
import asyncio, json

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/stream")
async def chat_stream(
    req: ChatRequest,
    x_session_token: str = Header(..., alias="X-Session-Token"),
):
    # ① Tavily 웹 검색
    query = f"{req.subject + ' ' if req.subject else ''}{req.question} 정보처리감리사"
    search = await tavily.search(query, max_results=5, search_depth="advanced")
    search_context = search["context"]
    confidence     = search["confidence"]
    sources = [
        {"title": r.get("title", ""), "url": r.get("url", ""), "score": r.get("score", 0)}
        for r in search.get("results", [])[:5]
    ]

    svc = LLMService()

    # ② 사전 추론 (QA Agent think 노드 패턴) — 스트리밍 전 1회 LLM 호출
    think_llm = svc.get_llm(x_session_token, run_name="사전 추론", tags=["chat", "think"])
    reasoning_prompt = (
        f"[검색 컨텍스트]\n{search_context[:800]}\n\n"
        f"[질문] {req.question}\n\n"
        "위 컨텍스트를 참고하여 핵심 개념과 답변 방향을 2~3문장으로 간략히 정리하세요."
    )
    try:
        thinking_response = await think_llm.ainvoke([HumanMessage(content=reasoning_prompt)])
        thinking = thinking_response.content
    except Exception:
        thinking = ""

    # ③ 최종 답변용 LLM 구성
    llm = svc.get_llm(x_session_token, run_name="챗봇 답변", tags=["chat"])
    eval_llm = svc.get_llm(x_session_token, run_name="챗봇 품질 평가", tags=["evaluate", "chat"])

    system_msg = (
        "당신은 정보처리감리사 시험 전문 학습 도우미입니다. "
        "웹 검색으로 수집한 최신 정보를 활용하여 정확하고 상세한 답변을 마크다운 형식으로 제공하세요."
    )
    if req.subject:
        system_msg += f" 현재 과목: {req.subject}"

    user_content = req.question
    if search_context:
        user_content = (
            f"[웹 검색 참고 자료]\n{search_context[:1500]}\n\n"
            + (f"[사전 추론]\n{thinking[:500]}\n\n" if thinking else "")
            + f"[질문]\n{req.question}\n\n"
            "위 자료와 추론을 참고하여 답변하세요. 출처 인용 시 [출처 N] 형식을 사용하세요."
        )

    messages = [SystemMessage(content=system_msg), HumanMessage(content=user_content)]

    # ④ SSE 스트리밍 + 완료 후 평가
    async def generator():
        full_answer = ""
        try:
            async for chunk in llm.astream(messages):
                if chunk.content:
                    full_answer += chunk.content
                    yield f"data: {json.dumps({'token': chunk.content}, ensure_ascii=False)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"

        yield "data: [DONE]\n\n"

        # ⑤ 평가 실행 (할루시네이션 + 관련성) — [DONE] 이후
        evaluation = await evaluate_response(
            question=req.question,
            answer=full_answer,
            context=search_context,
            llm=eval_llm,
        )

        meta = {
            "type":         "metadata",
            "thinking":     thinking,
            "confidence":   confidence,
            "sources":      sources,
            "evaluation":   evaluation,
            "search_query": query,
        }
        yield f"data: {json.dumps(meta, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/history/{session_id}")
async def get_chat_history(session_id: str):
    return []
