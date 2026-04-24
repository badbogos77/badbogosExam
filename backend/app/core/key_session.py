"""
[학습] app/core/key_session.py — API Key 인메모리 세션 관리

보안 원칙: 사용자의 API Key(OpenAI/Anthropic)를 클라이언트에 저장하지 않습니다.
대신 서버 메모리에 UUID 토큰 → 키 매핑을 보관하고,
클라이언트는 토큰만 X-Session-Token 헤더로 전송합니다.

주의: _sessions는 딕셔너리(dict)로 서버 메모리에만 존재합니다.
      → 서버가 재시작되면 모든 세션이 초기화됩니다.
      → 멀티 프로세스 환경(여러 워커)에서는 워커마다 독립적인 세션을 가집니다.
"""

import uuid
import time
from typing import Optional

# [학습] 모듈 수준 딕셔너리 = 앱 전체 라이프타임 동안 유지되는 인메모리 저장소
# 구조: { "uuid-token": { "api_key": "sk-...", "provider": "openai", ... } }
_sessions: dict = {}

# 세션 유효시간 (초) — 1시간 후 자동 만료
SESSION_TTL = 3600  # 1시간


def register_key(api_key: str, provider: str, model: str) -> str:
    """
    [학습] API Key를 등록하고 세션 토큰을 발급합니다.

    uuid.uuid4() = 랜덤 UUID 생성 → 충돌 가능성이 극히 낮아 토큰으로 적합합니다.
    time.time() = 현재 Unix 타임스탬프(초) → expires_at으로 만료 시점을 계산합니다.
    등록 후 _purge_expired()로 만료된 세션을 정리해 메모리 낭비를 방지합니다.
    """
    token = str(uuid.uuid4())
    _sessions[token] = {
        "api_key": api_key,
        "provider": provider,
        "model": model,
        "expires_at": time.time() + SESSION_TTL,  # 현재 시각 + 1시간
    }
    _purge_expired()
    return token


def resolve_key(token: str) -> Optional[dict]:
    """
    [학습] 토큰으로 세션 정보를 조회합니다.

    토큰이 없거나 만료된 경우 None을 반환합니다.
    만료된 세션은 즉시 삭제해 메모리를 정리합니다.
    LLM 호출 전 이 함수로 유효성을 검증합니다.
    """
    s = _sessions.get(token)
    if not s:
        return None
    if time.time() > s["expires_at"]:  # 현재 시각이 만료 시각을 넘었으면
        del _sessions[token]
        return None
    return s


def revoke_key(token: str) -> None:
    """
    [학습] 로그아웃 시 세션을 즉시 삭제합니다.
    dict.pop(key, default) = 키가 없어도 예외 없이 None 반환합니다.
    """
    _sessions.pop(token, None)


def _purge_expired():
    """
    [학습] 만료된 세션을 일괄 삭제합니다.

    딕셔너리를 순회하면서 바로 삭제하면 RuntimeError가 발생하므로
    먼저 삭제할 키 목록을 리스트로 만든 후 삭제합니다.
    (리스트 컴프리헨션으로 조건에 맞는 키만 추출)
    """
    now = time.time()
    # 만료된 토큰 키 목록 수집 후 삭제
    for t in [k for k, v in _sessions.items() if now > v["expires_at"]]:
        del _sessions[t]
