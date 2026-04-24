from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel
from app.core.key_session import register_key, revoke_key

router = APIRouter(prefix="/api/auth", tags=["auth"])


class KeyRegisterRequest(BaseModel):
    api_key: str
    provider: str = "openai"
    model: str = "gpt-4o"


class KeyRegisterResponse(BaseModel):
    session_token: str
    expires_in: int
    provider: str
    model: str


@router.post("/register-key", response_model=KeyRegisterResponse)
async def register_api_key(req: KeyRegisterRequest):
    """API Key 등록 → 세션 토큰 발급. 응답에 Key 포함 안 함."""
    key = req.api_key.strip()
    if not key:
        raise HTTPException(400, "API Key가 비어있습니다.")
    if req.provider == "openai" and not key.startswith("sk-"):
        raise HTTPException(400, "OpenAI Key 형식 오류 (sk-... 로 시작해야 함)")
    if req.provider == "anthropic" and not key.startswith("sk-ant-"):
        raise HTTPException(400, "Anthropic Key 형식 오류 (sk-ant-... 로 시작해야 함)")

    token = register_key(key, req.provider, req.model)
    return KeyRegisterResponse(
        session_token=token,
        expires_in=3600,
        provider=req.provider,
        model=req.model,
    )


@router.delete("/revoke-key")
async def revoke_api_key(
    x_session_token: str = Header(..., alias="X-Session-Token"),
):
    revoke_key(x_session_token)
    return {"message": "세션 종료됨"}
