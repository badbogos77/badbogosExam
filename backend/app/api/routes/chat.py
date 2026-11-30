"""
[학습] app/api/routes/chat.py — 챗봇 SSE 스트리밍 엔드포인트

SSE(Server-Sent Events) 방식으로 LLM 답변을 실시간 스트리밍합니다.
SSE는 서버 → 클라이언트 단방향 이벤트 스트림으로,
WebSocket보다 단순하고 HTTP/1.1에서도 동작합니다.

전체 처리 흐름:
  ① Tavily 웹 검색 (키가 있을 때)
  ② 답변 스트리밍 (토큰 단위, LLM 호출 1회)
  ③ [DONE] 전송 → 화면은 이 시점에 답변을 확정
  ④ 평가 실행 (CHAT_EVALUATION_ENABLED=true 일 때만)
  ⑤ 메타데이터 전송 (confidence, sources, evaluation)

SSE 메시지 형식:
  data: {"token": "안녕"}\n\n   ← 토큰 스트리밍
  data: {"error": "..."}\n\n    ← 생성 실패 (이후 메타데이터 없음)
  data: [DONE]\n\n               ← 스트리밍 종료
  data: {"type": "metadata", ...}\n\n  ← 부가 정보
"""

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from app.services.llm_service import LLMService
from app.services.tavily_service import tavily
from app.services.evaluation_service import evaluate_response
from app.services.structured_output import describe_llm_error
from app.models.schemas import ChatRequest
from app.config import settings
from langchain_core.messages import SystemMessage, HumanMessage
import json
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/stream")
async def chat_stream(req: ChatRequest):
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

    # ② 답변용 LLM 설정
    llm = svc.get_llm(run_name="챗봇 답변", tags=["chat"])

    # 시스템 메시지: LLM의 역할을 정의합니다
    system_msg = (
        "당신은 정보처리감리사 시험 전문 학습 도우미입니다. "
        "웹 검색으로 수집한 최신 정보를 활용하여 정확하고 상세한 답변을 마크다운 형식으로 제공하세요."
    )
    if req.subject:
        system_msg += f" 현재 과목: {req.subject}"

    # [학습] 검색 결과 + 질문을 하나의 프롬프트로 구성합니다
    user_content = req.question
    if search_context:
        user_content = (
            f"[웹 검색 참고 자료]\n{search_context[:1500]}\n\n"
            + f"[질문]\n{req.question}\n\n"
            "위 자료를 참고하여 답변하세요. 출처 인용 시 [출처 N] 형식을 사용하세요."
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
            logger.warning("[Chat] 답변 생성 실패: %s", type(e).__name__)
            message = describe_llm_error(e)[1]
            yield f"data: {json.dumps({'error': message}, ensure_ascii=False)}\n\n"
            return
        if not full_answer.strip():
            yield f"data: {json.dumps({'error': 'AI가 답변을 만들지 못했습니다.'}, ensure_ascii=False)}\n\n"
            return

        # 스트리밍 완료 신호 (프론트엔드는 [DONE]을 받으면 답변을 화면에 확정)
        yield "data: [DONE]\n\n"

        # ④ 품질 평가 (설정으로 켠 경우만, 사용자는 이미 답변을 받은 상태)
        evaluation = None
        if settings.chat_evaluation_enabled:
            eval_llm = svc.get_llm(run_name="챗봇 품질 평가", tags=["evaluate", "chat"], temperature=0)
            evaluation = await evaluate_response(
                question=req.question,
                answer=full_answer,
                context=search_context,
                llm=eval_llm,
            )

        # 메타데이터 SSE 이벤트: type="metadata"로 토큰 이벤트와 구분
        meta = {
            "type":         "metadata",
            "confidence":   confidence,   # Tavily 검색 신뢰도
            "sources":      sources,      # 검색 출처 목록
            "evaluation":   evaluation,   # 평가를 끈 경우 None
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
