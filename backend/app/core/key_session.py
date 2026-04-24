import uuid
import time
from typing import Optional

_sessions: dict = {}
SESSION_TTL = 3600  # 1시간


def register_key(api_key: str, provider: str, model: str) -> str:
    token = str(uuid.uuid4())
    _sessions[token] = {
        "api_key": api_key,
        "provider": provider,
        "model": model,
        "expires_at": time.time() + SESSION_TTL,
    }
    _purge_expired()
    return token


def resolve_key(token: str) -> Optional[dict]:
    s = _sessions.get(token)
    if not s:
        return None
    if time.time() > s["expires_at"]:
        del _sessions[token]
        return None
    return s


def revoke_key(token: str) -> None:
    _sessions.pop(token, None)


def _purge_expired():
    now = time.time()
    for t in [k for k, v in _sessions.items() if now > v["expires_at"]]:
        del _sessions[t]
