"""
[학습] app/api/routes/auth.py — API Key 등록/해제 엔드포인트

보안 설계 원칙:
  - 사용자의 API Key를 클라이언트(브라우저)에 저장하지 않습니다.
  - Key는 서버 메모리에만 보관하고, 클라이언트는 UUID 토큰만 가집니다.
  - 응답에 API Key를 포함하지 않습니다.

엔드포인트:
  POST /api/auth/register-key → 세션 토큰 발급
  DELETE /api/auth/revoke-key → 세션 종료 (로그아웃)
"""

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel
from app.core.key_session import register_key, revoke_key

# [학습] APIRouter = 라우터 그룹 생성
# prefix="/api/auth" → 이 라우터의 모든 경로 앞에 /api/auth가 붙음
# tags=["auth"]      → Swagger UI에서 묶어서 표시
router = APIRouter(prefix="/api/auth", tags=["auth"])


class KeyRegisterRequest(BaseModel):
    """API Key 등록 요청 스키마"""
    api_key: str
    provider: str = "openai"         # "openai" 또는 "anthropic"
    model: str = "gpt-4o"


class KeyRegisterResponse(BaseModel):
    """
    [학습] API Key 등록 응답
    응답에 api_key를 포함하지 않습니다 (보안).
    expires_in은 세션 유효시간(초) — 클라이언트가 타이머를 설정할 수 있습니다.
    """
    session_token: str
    expires_in: int
    provider: str
    model: str


@router.post("/register-key", response_model=KeyRegisterResponse)
async def register_api_key(req: KeyRegisterRequest):
    """
    [학습] API Key를 등록하고 세션 토큰을 발급합니다.

    유효성 검사:
      1. 빈 Key 거부
      2. OpenAI Key → "sk-" 로 시작해야 함
      3. Anthropic Key → "sk-ant-" 로 시작해야 함

    response_model=KeyRegisterResponse → FastAPI가 이 스키마로 응답을 직렬화합니다.
    스키마에 없는 필드(예: api_key)는 자동으로 제외됩니다.
    """
    key = req.api_key.strip()
    if not key:
        raise HTTPException(400, "API Key가 비어있습니다.")
    if req.provider == "openai" and not key.startswith("sk-"):
        raise HTTPException(400, "OpenAI Key 형식 오류 (sk-... 로 시작해야 함)")
    if req.provider == "anthropic" and not key.startswith("sk-ant-"):
        raise HTTPException(400, "Anthropic Key 형식 오류 (sk-ant-... 로 시작해야 함)")

    # 유효한 Key를 메모리 세션에 등록하고 UUID 토큰 반환
    token = register_key(key, req.provider, req.model)
    return KeyRegisterResponse(
        session_token=token,
        expires_in=3600,     # 1시간
        provider=req.provider,
        model=req.model,
    )


@router.delete("/revoke-key")
async def revoke_api_key(
    x_session_token: str = Header(..., alias="X-Session-Token"),
):
    """
    [학습] 세션 토큰을 해제합니다 (로그아웃).

    Header(..., alias="X-Session-Token"):
      - ... = 필수 파라미터 (없으면 422 에러)
      - alias = 실제 HTTP 헤더 이름 (대소문자 무관)
    revoke_key()는 딕셔너리에서 토큰을 제거합니다.
    """
    revoke_key(x_session_token)
    return {"message": "세션 종료됨"}
