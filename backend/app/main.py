from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import auth, study, chat, quiz, notes, dashboard, files
from app.api.routes import langsmith as langsmith_router
from app.middleware.log_sanitizer import setup_log_filter
from app.models.database import init_db
from app.core.langsmith_setup import init_langsmith, set_status
from dotenv import load_dotenv
import os

load_dotenv()
setup_log_filter()

app = FastAPI(title="정보처리감리사 시험 준비 API", version="1.0.0")

origins = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    res = await call_next(request)
    res.headers["X-Content-Type-Options"] = "nosniff"
    res.headers["X-Frame-Options"] = "DENY"
    res.headers["Referrer-Policy"] = "no-referrer"
    res.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "connect-src 'self' https://api.openai.com https://api.anthropic.com "
        "https://api.smith.langchain.com"
    )
    return res


app.include_router(auth.router)
app.include_router(study.router)
app.include_router(chat.router)
app.include_router(quiz.router)
app.include_router(notes.router)
app.include_router(dashboard.router)
app.include_router(files.router)
app.include_router(langsmith_router.router)


@app.on_event("startup")
async def startup():
    # 배포 환경에서 필요한 디렉터리 자동 생성
    import os
    for d in ["data", "data/docs", "data/saved_files", "data/study_materials", "data/past_exams"]:
        os.makedirs(d, exist_ok=True)
    init_db()
    status = init_langsmith()
    set_status(status)


@app.get("/health")
async def health():
    from app.core.langsmith_setup import get_status
    ls = get_status()
    return {
        "status": "ok",
        "langsmith": ls.get("enabled", False),
        "langsmith_project": ls.get("project"),
    }
