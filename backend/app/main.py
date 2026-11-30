"""
[학습] app/main.py — FastAPI 애플리케이션 진입점

FastAPI 앱 생성 → 미들웨어 등록 → 라우터 등록 → 시작 이벤트 처리 순으로 실행됩니다.
uvicorn main:app --reload 로 실행하면 이 파일의 app 객체를 서버가 구동합니다.
"""

import asyncio
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from app.api.routes import study, chat, quiz, notes, dashboard, files
from app.api.routes import langsmith as langsmith_router
from app.middleware.log_sanitizer import setup_log_filter
from app.models.database import init_db
from app.core.langsmith_setup import init_langsmith, set_status
from app.services import pdf_service
from app.services.structured_output import LLM_ERRORS, describe_llm_error
from dotenv import load_dotenv
import os

# [학습] load_dotenv() = 현재 디렉터리의 .env 파일을 os.environ에 로드합니다
# pydantic-settings가 나중에 읽지만, 이 시점에 미리 환경변수를 세팅해 두면
# os.getenv() 를 직접 쓰는 코드에서도 값을 사용할 수 있습니다
load_dotenv()

# [학습] 로그에서 API Key 같은 민감한 정보를 자동 마스킹하는 필터 등록
setup_log_filter()

# [학습] FastAPI 앱 인스턴스 생성 — 이 객체가 HTTP 요청을 받고 응답합니다
app = FastAPI(title="정보처리감리사 시험 준비 API", version="1.0.0")

# [학습] CORS (Cross-Origin Resource Sharing) 설정
# 브라우저는 다른 출처(origin)에서 API를 호출할 때 CORS 정책을 적용합니다.
# allow_origins에 프론트엔드 주소를 추가해야 Vue 앱에서 이 API를 호출할 수 있습니다.
# .env 의 CORS_ORIGINS 값으로 설정 (쉼표 구분 복수 도메인 가능)
origins = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,   # 쿠키/인증 헤더 허용
    allow_methods=["*"],      # GET, POST, DELETE 등 모든 HTTP 메서드 허용
    allow_headers=["*"],      # 모든 요청 헤더 허용
)


async def llm_error(request: Request, exc: Exception):
    """AI 호출 오류는 더미값 대신 원인이 담긴 502/503/504 로 알립니다."""
    status, message = describe_llm_error(exc)
    return JSONResponse(status_code=status, content={"detail": message})


for error_type in LLM_ERRORS:
    app.add_exception_handler(error_type, llm_error)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """
    [학습] 보안 HTTP 응답 헤더 미들웨어
    모든 응답에 아래 헤더를 자동으로 추가합니다:

    - X-Content-Type-Options: nosniff
        브라우저가 Content-Type을 무시하고 MIME 스니핑하는 것을 방지

    - X-Frame-Options: DENY
        이 페이지가 <iframe>에 삽입되는 것을 차단 (클릭재킹 공격 방지)

    - Referrer-Policy: no-referrer
        다른 사이트로 이동 시 Referer 헤더를 보내지 않음 (정보 유출 방지)

    - Content-Security-Policy (CSP):
        스크립트·스타일·연결 허용 출처를 명시적으로 제한합니다.
        connect-src는 같은 출처만 허용하고, 글꼴은 Google Fonts를 허용합니다.
    """
    res = await call_next(request)
    res.headers["X-Content-Type-Options"] = "nosniff"
    res.headers["X-Frame-Options"] = "DENY"
    res.headers["Referrer-Policy"] = "no-referrer"
    res.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; connect-src 'self'; img-src 'self' data:; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com"
    )
    return res


# [학습] 라우터 등록 — 각 파일의 router 객체를 app에 연결합니다
# 각 라우터는 prefix(예: /api/study)와 태그를 자체적으로 정의합니다
app.include_router(study.router)
app.include_router(chat.router)
app.include_router(quiz.router)
app.include_router(notes.router)
app.include_router(dashboard.router)
app.include_router(files.router)
app.include_router(langsmith_router.router)


@app.on_event("startup")
async def startup():
    """
    [학습] @app.on_event("startup") = 서버가 시작될 때 딱 한 번 실행되는 코드
    Render(클라우드) 같은 환경에서는 파일 시스템이 비어있을 수 있으므로
    필요한 디렉터리를 미리 생성합니다. exist_ok=True → 이미 있으면 무시합니다.
    """
    import os
    for d in ["data", "data/docs", "data/saved_files", "data/study_materials", "data/past_exams"]:
        os.makedirs(d, exist_ok=True)

    # [학습] SQLAlchemy 테이블 생성 + 스키마 마이그레이션 실행
    init_db()

    # 기출 PDF를 백그라운드에서 미리 읽습니다 (서버는 바로 요청을 받습니다)
    app.state.pdf_preload = asyncio.create_task(asyncio.to_thread(pdf_service.preload))

    # [학습] LangSmith 연결 초기화 — 성공/실패 결과를 전역 상태에 저장
    status = init_langsmith()
    set_status(status)


@app.get("/health")
async def health():
    """
    [학습] 헬스체크 엔드포인트
    배포 플랫폼(Render, AWS ECS 등)이 서버 생존 여부를 확인할 때 이 경로를 호출합니다.
    LangSmith 연결 상태도 함께 반환해 디버깅에 활용합니다.
    """
    from app.core.langsmith_setup import get_status
    ls = get_status()
    return {
        "status": "ok",
        "langsmith": ls.get("enabled", False),
        "langsmith_project": ls.get("project"),
    }


# [학습] 빌드한 화면(frontend/dist)이 STATIC_DIR 에 있으면 함께 제공합니다 (Docker 실행용).
# 개발할 때는 이 폴더가 없고 Vite 개발 서버(5173)를 사용합니다.
# 모든 API 라우트보다 뒤에 등록해야 합니다.
STATIC_DIR = Path(os.getenv("STATIC_DIR", Path(__file__).parent.parent / "static")).resolve()

if (STATIC_DIR / "index.html").is_file():

    @app.get("/{path:path}", include_in_schema=False)
    async def frontend(path: str):
        """파일이 있으면 그 파일, 없으면 index.html (Vue Router history 모드)"""
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "Not Found")
        target = (STATIC_DIR / path).resolve()
        if target.is_relative_to(STATIC_DIR) and target.is_file():
            return FileResponse(target)
        return FileResponse(STATIC_DIR / "index.html")
