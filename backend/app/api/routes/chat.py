"""
[학습] app/api/routes/chat.py — 챗봇 SSE 스트리밍 엔드포인트

SSE(Server-Sent Events) 방식으로 LLM 답변을 실시간 스트리밍합니다.
SSE는 서버 → 클라이언트 단방향 이벤트 스트림으로,
WebSocket보다 단순하고 HTTP/1.1에서도 동작합니다.

전체 처리 흐름 (5단계):
  ① Tavily 웹 검색 (외부 API 호출)
  ② 사전 추론 (think 단계 LLM 호출)
  ③ 최종 답변 스트리밍 (토큰 단위)
  ④ 평가 실행 (할루시네이션 + 관련성)
  ⑤ 메타데이터 전송 (thinking, confidence, sources, evaluation)

SSE 메시지 형식:
  data: {"token": "안녕"}\n\n   ← 토큰 스트리밍
  data: [DONE]\n\n               ← 스트리밍 종료
  data: {"type": "metadata", ...}\n\n  ← 부가 정보
"""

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
    """
    [학습] 챗봇 SSE 스트리밍 엔드포인트

    StreamingResponse: 제너레이터 함수가 yield하는 값을 순서대로 클라이언트에 전송합니다.
    media_type="text/event-stream": SSE 표준 Content-Type
    X-Accel-Buffering: no → Nginx 리버스 프록시의 버퍼링을 비활성화해 실시간 스트리밍을 보장합니다.
    """
    # ① Tavily 웹 검색: 과목이 있으면 쿼리에 포함해 검색 정확도를 높입니다
    query = f"{req.subject + ' ' if req.subject else ''}{req.question} 정보처리감리사"
    search = await tavily.search(query, max_results=5, search_depth="advanced")
    search_context = search["context"]
    confidence     = search["confidence"]
    sources = [
        {"title": r.get("title", ""), "url": r.get("url", ""), "score": r.get("score", 0)}
        for r in search.get("results", [])[:5]
    ]

    svc = LLMService()

    # ② 사전 추론 (think 단계): QA Agent의 reasoning_step 노드와 동일한 패턴
    # 검색 결과를 보고 핵심 개념을 정리한 후 답변에 활용합니다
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
        thinking = ""   # 사전 추론 실패 시 빈 문자열로 처리 (답변은 계속 진행)

    # ③ 최종 답변용 LLM 설정
    llm = svc.get_llm(x_session_token, run_name="챗봇 답변", tags=["chat"])
    eval_llm = svc.get_llm(x_session_token, run_name="챗봇 품질 평가", tags=["evaluate", "chat"])

    # 시스템 메시지: LLM의 역할을 정의합니다
    system_msg = (
        "당신은 정보처리감리사 시험 전문 학습 도우미입니다. "
        "웹 검색으로 수집한 최신 정보를 활용하여 정확하고 상세한 답변을 마크다운 형식으로 제공하세요."
    )
    if req.subject:
        system_msg += f" 현재 과목: {req.subject}"

    # [학습] 검색 결과 + 사전 추론 + 질문을 하나의 프롬프트로 구성합니다
    user_content = req.question
    if search_context:
        user_content = (
            f"[웹 검색 참고 자료]\n{search_context[:1500]}\n\n"
            + (f"[사전 추론]\n{thinking[:500]}\n\n" if thinking else "")
            + f"[질문]\n{req.question}\n\n"
            "위 자료와 추론을 참고하여 답변하세요. 출처 인용 시 [출처 N] 형식을 사용하세요."
        )

    messages = [SystemMessage(content=system_msg), HumanMessage(content=user_content)]

    # ④ SSE 제너레이터 함수
    async def generator():
        """
        [학습] async 제너레이터 함수
        yield로 값을 반환하면 StreamingResponse가 즉시 클라이언트에 전송합니다.

        astream(): 비동기 스트리밍 메서드 — 토큰이 생성될 때마다 chunk를 반환합니다.
        json.dumps(ensure_ascii=False): 한글이 유니코드 이스케이프(\\uXXXX) 대신 그대로 출력됩니다.

        SSE 형식: "data: {JSON}\n\n" (줄바꿈 2개가 이벤트 구분자)
        """
        full_answer = ""
        try:
            async for chunk in llm.astream(messages):
                if chunk.content:
                    full_answer += chunk.content
                    # 토큰 단위로 SSE 이벤트 전송
                    yield f"data: {json.dumps({'token': chunk.content}, ensure_ascii=False)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"

        # 스트리밍 완료 신호 (프론트엔드에서 [DONE]을 받으면 스트리밍 종료 처리)
        yield "data: [DONE]\n\n"

        # ⑤ 품질 평가 ([DONE] 이후 실행 — 사용자는 이미 답변을 받은 상태)
        evaluation = await evaluate_response(
            question=req.question,
            answer=full_answer,
            context=search_context,
            llm=eval_llm,
        )

        # 메타데이터 SSE 이벤트: type="metadata"로 토큰 이벤트와 구분
        meta = {
            "type":         "metadata",
            "thinking":     thinking,     # 사전 추론 내용
            "confidence":   confidence,   # Tavily 검색 신뢰도
            "sources":      sources,      # 검색 출처 목록
            "evaluation":   evaluation,   # 할루시네이션 + 관련성 평가
            "search_query": query,
        }
        yield f"data: {json.dumps(meta, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",          # 브라우저 캐싱 방지
            "X-Accel-Buffering": "no",            # Nginx 버퍼링 비활성화
        },
    )


@router.get("/history/{session_id}")
async def get_chat_history(session_id: str):
    """
    [학습] 대화 이력 조회 엔드포인트 (현재 미구현 — 빈 배열 반환)
    대화 이력을 DB에 저장하지 않아 새로고침 시 이력이 사라집니다.
    """
    return []
