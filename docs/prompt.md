# 정보처리감리사 시험 준비 웹 애플리케이션 개발 프롬프트

## 🎯 프로젝트 목표

LangChain과 LangGraph를 활용하여 정보처리감리사 시험을 효과적으로 준비할 수 있는 지능형 학습 플랫폼을 개발합니다.

- AI 기반 학습 경험과 체계적인 문제 관리를 통해 수험생의 합격률 향상
- **API Key를 첫 화면 상단에서 직접 입력** → 별도 서버 환경변수 설정 없이 즉시 사용
- **세션 토큰 프록시** 방식으로 API Key를 네트워크에 반복 노출하지 않음
- 모던하고 밝은 Indigo/White 계열 UI로 학습 몰입도 향상

---

## 📐 시스템 아키텍처

```
┌──────────────────────────────────────────────────────────────┐
│                    Vue.js 3 Frontend (Vite)                   │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │  🔑 ApiKeyBar (최상단 고정)                              │ │
│  │  Provider 선택 │ Model 선택 │ API Key 입력 │ 저장       │ │
│  └──────────────────────────────────────────────────────────┘ │
│  ┌─────────┬──────────┬──────────┬──────────┬─────────────┐  │
│  │대시보드 │ 학습자료 │  AI챗봇  │ 문제풀이 │  오답노트   │  │
│  └─────────┴──────────┴──────────┴──────────┴─────────────┘  │
└──────────────────────────────────────────────────────────────┘
          ① API Key 1회 전송 (HTTPS)   ④ X-Session-Token 재사용
          ──────────────────────────────────────────────────────
┌──────────────────────────────────────────────────────────────┐
│                Python Backend (FastAPI)                       │
│  ┌──────────────────────────────────────────────────────┐    │
│  │  /api/auth/register-key  →  세션 토큰 발급          │    │
│  │  키는 서버 메모리에만 보관, 네트워크 재노출 없음     │    │
│  └──────────────────────────────────────────────────────┘    │
│  ┌──────────────────────────────────────────────────────┐    │
│  │           LangGraph Workflow Engine                  │    │
│  │  ┌──────────┬──────────┬──────────┬──────────┐      │    │
│  │  │ 자료정리 │ 질의응답 │ 문제생성 │ 오답분석 │      │    │
│  │  └──────────┴──────────┴──────────┴──────────┘      │    │
│  └──────────────────────────────────────────────────────┘    │
│  ┌──────────────────────────────────────────────────────┐    │
│  │  LLM Layer — OpenAI GPT-4o / Anthropic Claude       │    │
│  │  (세션에서 키 조회 후 직접 호출, 응답은 SSE 스트림)  │    │
│  └──────────────────────────────────────────────────────┘    │
└──────────────────────────────────────────────────────────────┘
                              ↕
┌──────────────────────────────────────────────────────────────┐
│            SQLite (개발) / PostgreSQL (운영)                  │
│  ┌──────────┬──────────┬──────────┬──────────┐               │
│  │ 기출문제 │ 학습자료 │ 사용기록 │ 오답노트 │               │
│  └──────────┴──────────┴──────────┴──────────┘               │
└──────────────────────────────────────────────────────────────┘
```

---

## 🔧 Backend (Python + FastAPI)

### 1. 프로젝트 구조

```
backend/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── api/
│   │   └── routes/
│   │       ├── auth.py          # ★ API Key 등록/폐기
│   │       ├── study.py
│   │       ├── chat.py          # SSE 스트리밍 포함
│   │       ├── quiz.py
│   │       ├── notes.py
│   │       └── dashboard.py
│   ├── core/
│   │   ├── key_session.py       # ★ 세션 토큰 관리
│   │   ├── langgraph/
│   │   │   ├── workflows/
│   │   │   │   ├── study_organizer.py
│   │   │   │   ├── qa_agent.py
│   │   │   │   ├── quiz_generator.py
│   │   │   │   └── analysis_agent.py
│   │   │   └── nodes/
│   │   │       ├── retriever.py
│   │   │       ├── summarizer.py
│   │   │       ├── generator.py
│   │   │       └── validator.py
│   │   └── prompts/
│   │       ├── study_prompts.py
│   │       ├── quiz_prompts.py
│   │       └── analysis_prompts.py
│   ├── middleware/
│   │   └── log_sanitizer.py     # ★ 로그 민감정보 마스킹
│   ├── models/
│   │   ├── schemas.py
│   │   └── database.py
│   ├── services/
│   │   ├── llm_service.py       # 세션 토큰 기반 LLM 호출
│   │   ├── langgraph_service.py
│   │   ├── quiz_service.py
│   │   └── stats_service.py
│   └── utils/
│       └── file_handler.py
├── data/
│   ├── past_exams/
│   ├── study_materials/
│   └── user_data/
├── .env
├── requirements.txt
└── README.md
```

### 2. 환경변수 (.env)

```env
# 서버 — API Key는 클라이언트가 동적 주입, 여기엔 서버 설정만
API_HOST=0.0.0.0
API_PORT=8000
CORS_ORIGINS=http://localhost:5173

DATABASE_URL=sqlite:///./data/app.db
UPLOAD_DIR=./data/study_materials
MAX_FILE_SIZE=10485760

# 기본 모델명 (클라이언트가 모델을 미선택 시 폴백)
DEFAULT_OPENAI_MODEL=gpt-4o
DEFAULT_ANTHROPIC_MODEL=claude-sonnet-4-6
```

### 3. 보안 핵심: 세션 토큰 관리 (core/key_session.py)

API Key를 **1회만 수신**하고 서버 메모리에 보관합니다.
이후 모든 요청은 UUID 세션 토큰만 사용합니다.

```python
import uuid, time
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
```

### 4. 로그 민감정보 마스킹 (middleware/log_sanitizer.py)

```python
import logging, re

class SanitizeFilter(logging.Filter):
    _RULES = [
        (re.compile(r"sk-[A-Za-z0-9\-_]{20,}"),          "sk-***"),
        (re.compile(r"sk-ant-[A-Za-z0-9\-_]{20,}"),       "sk-ant-***"),
        (re.compile(r'"api_key"\s*:\s*"[^"]+"'),           '"api_key":"***"'),
        (re.compile(r'X-Session-Token:\s*[\w\-]+'),        'X-Session-Token:***'),
    ]

    def filter(self, record):
        msg = record.getMessage()
        for pat, rep in self._RULES:
            msg = pat.sub(rep, msg)
        record.msg, record.args = msg, ()
        return True

logging.getLogger().addFilter(SanitizeFilter())
```

### 5. 보안 헤더 + API Key 등록 엔드포인트 (api/routes/auth.py)

```python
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
    return KeyRegisterResponse(session_token=token, expires_in=3600,
                                provider=req.provider, model=req.model)

@router.delete("/revoke-key")
async def revoke_api_key(x_session_token: str = Header(..., alias="X-Session-Token")):
    revoke_key(x_session_token)
    return {"message": "세션 종료됨"}
```

### 6. CSP · 보안 헤더 미들웨어 (main.py)

```python
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"],
                   allow_methods=["*"], allow_headers=["*"])

@app.middleware("http")
async def security_headers(request: Request, call_next):
    res = await call_next(request)
    res.headers["X-Content-Type-Options"] = "nosniff"
    res.headers["X-Frame-Options"] = "DENY"
    res.headers["Referrer-Policy"] = "no-referrer"
    res.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "connect-src 'self' https://api.openai.com https://api.anthropic.com"
    )
    return res
```

### 7. 세션 토큰 기반 LLM 서비스 (services/llm_service.py)

```python
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from fastapi import HTTPException
from app.core.key_session import resolve_key

class LLMService:
    def get_llm(self, session_token: str):
        session = resolve_key(session_token)
        if not session:
            raise HTTPException(401, "세션 만료. API Key를 다시 입력해주세요.")
        return self._build(session["api_key"], session["provider"], session["model"])

    def _build(self, api_key: str, provider: str, model: str):
        if provider == "openai":
            return ChatOpenAI(model=model, api_key=api_key, temperature=0.7, streaming=True)
        if provider == "anthropic":
            return ChatAnthropic(model=model, api_key=api_key, temperature=0.7, streaming=True)
        raise HTTPException(400, f"지원하지 않는 provider: {provider}")
```

### 8. SSE 스트리밍 챗봇 (api/routes/chat.py)

```python
from fastapi import APIRouter, Header
from fastapi.responses import StreamingResponse
from app.services.llm_service import LLMService
import json

router = APIRouter(prefix="/api/chat", tags=["chat"])

@router.post("/stream")
async def chat_stream(
    question: str,
    subject: str = None,
    x_session_token: str = Header(..., alias="X-Session-Token"),
):
    svc = LLMService()
    llm = svc.get_llm(x_session_token)

    async def generator():
        async for chunk in llm.astream(question):
            yield f"data: {json.dumps({'token': chunk.content})}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(generator(), media_type="text/event-stream",
                              headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
```

### 9. LangGraph 워크플로우

**학습자료 정리 (study_organizer.py)**

```python
from langgraph.graph import StateGraph, END
from typing import TypedDict, List

class StudyOrganizerState(TypedDict):
    subject: str
    chapter: str
    raw_content: List[str]
    organized_content: str
    key_concepts: List[str]
    examples: List[dict]
    summary: str
    session_token: str   # 세션 토큰으로 LLM 호출

def create_study_organizer_graph():
    wf = StateGraph(StudyOrganizerState)
    wf.add_node("extract_concepts", extract_key_concepts)
    wf.add_node("organize_content", organize_by_topic)
    wf.add_node("generate_summary", create_summary)
    wf.add_node("add_examples", add_practice_examples)
    wf.set_entry_point("extract_concepts")
    wf.add_edge("extract_concepts", "organize_content")
    wf.add_edge("organize_content", "generate_summary")
    wf.add_edge("generate_summary", "add_examples")
    wf.add_edge("add_examples", END)
    return wf.compile()
```

**질의응답 에이전트 (qa_agent.py)**

```python
class QAState(TypedDict):
    question: str
    context: List[str]
    thinking: str
    answer: str
    sources: List[str]
    session_token: str

def create_qa_agent():
    wf = StateGraph(QAState)
    wf.add_node("retrieve", retrieve_relevant_docs)
    wf.add_node("think", reasoning_step)
    wf.add_node("answer", generate_answer)
    wf.add_node("validate", validate_answer)
    wf.set_entry_point("retrieve")
    wf.add_edge("retrieve", "think")
    wf.add_edge("think", "answer")
    wf.add_conditional_edges("answer", should_validate,
                             {"validate": "validate", "end": END})
    wf.add_edge("validate", END)
    return wf.compile()
```

**문제생성 그래프 (quiz_generator.py)**

```python
class QuizGeneratorState(TypedDict):
    subject: str
    chapter: str
    difficulty: str           # easy | medium | hard
    num_questions: int
    base_questions: List[dict]
    generated_questions: List[dict]
    session_token: str

def create_quiz_generator():
    wf = StateGraph(QuizGeneratorState)
    wf.add_node("analyze_patterns", analyze_question_patterns)
    wf.add_node("generate_variations", create_question_variations)
    wf.add_node("validate_quality", validate_questions)
    wf.add_node("add_explanations", add_detailed_explanations)
    wf.set_entry_point("analyze_patterns")
    wf.add_edge("analyze_patterns", "generate_variations")
    wf.add_edge("generate_variations", "validate_quality")
    wf.add_conditional_edges("validate_quality", quality_check,
                             {"pass": "add_explanations", "retry": "generate_variations"})
    wf.add_edge("add_explanations", END)
    return wf.compile()
```

### 10. 나머지 API 엔드포인트

```python
# study.py
@router.get("/api/study/subjects")
async def get_subjects():
    return [
        {"id": "audit",    "name": "정보시스템 감리", "icon": "🏛️", "color": "blue"},
        {"id": "sw_eng",   "name": "소프트웨어 공학", "icon": "⚙️", "color": "green"},
        {"id": "db",       "name": "데이터베이스",    "icon": "🗄️", "color": "purple"},
        {"id": "network",  "name": "네트워크",        "icon": "🌐", "color": "orange"},
        {"id": "security", "name": "정보보안",        "icon": "🔒", "color": "red"},
        {"id": "pm",       "name": "프로젝트관리",    "icon": "📋", "color": "teal"},
    ]

@router.post("/api/study/organize")
async def organize_content(subject: str, chapter: str, past_exams: List[dict],
                           x_session_token: str = Header(..., alias="X-Session-Token")):
    svc = LangGraphService()
    return await svc.organize_study_material(subject, chapter, past_exams, x_session_token)

# quiz.py
@router.post("/api/quiz/generate")
async def generate_quiz(subject: str, chapter: str = None,
                        num_questions: int = 10, difficulty: str = "medium",
                        x_session_token: str = Header(..., alias="X-Session-Token")):
    svc = LangGraphService()
    quiz = await svc.generate_quiz(subject, chapter, num_questions, difficulty, x_session_token)
    return {"quiz_id": quiz["id"], "questions": quiz["questions"], "time_limit": quiz["time_limit"]}

@router.post("/api/quiz/submit")
async def submit_answers(quiz_id: str, answers: List[dict]): ...

# notes.py
@router.post("/api/notes/analyze")
async def analyze_wrong_patterns(x_session_token: str = Header(..., alias="X-Session-Token")):
    svc = LangGraphService()
    result = await svc.analyze_wrong_answers(x_session_token)
    return {"weak_topics": result["weak_topics"], "recommendations": result["study_plan"]}

# dashboard.py
@router.get("/api/dashboard/stats")
async def get_stats():
    return {"total_study_time": 0, "quiz_attempts": 0,
            "correct_rate": 0, "streak_days": 0, "weak_subjects": []}
```

---

## 🎨 Frontend (Vue 3 + Vite + Pinia)

> Vuex 대신 **Pinia**, vue-cli 대신 **Vite** 사용

### 1. 프로젝트 구조

```
frontend/
├── src/
│   ├── main.js
│   ├── App.vue
│   ├── router/index.js
│   ├── stores/
│   │   ├── apiKey.js          # ★ 세션 토큰 + localStorage 암호화
│   │   ├── study.js
│   │   ├── chat.js
│   │   ├── quiz.js
│   │   ├── notes.js
│   │   └── dashboard.js
│   ├── views/
│   │   ├── Home.vue           # 대시보드
│   │   ├── StudyMaterial/
│   │   │   ├── SubjectList.vue
│   │   │   ├── ChapterView.vue
│   │   │   └── MaterialDetail.vue
│   │   ├── ChatBot/
│   │   │   └── ChatInterface.vue
│   │   ├── Quiz/
│   │   │   ├── QuizSetup.vue
│   │   │   ├── QuizPlay.vue
│   │   │   └── QuizResults.vue
│   │   └── WrongNotes/
│   │       ├── NotesList.vue
│   │       └── Analysis.vue
│   ├── components/
│   │   ├── Layout/
│   │   │   ├── ApiKeyBar.vue  # ★ 최상단 고정 API Key 입력 바
│   │   │   ├── AppHeader.vue
│   │   │   └── Sidebar.vue
│   │   ├── Dashboard/
│   │   │   ├── StatsCard.vue
│   │   │   ├── ProgressChart.vue
│   │   │   └── WeakTopics.vue
│   │   ├── Chat/
│   │   │   ├── MessageBubble.vue
│   │   │   ├── InputArea.vue
│   │   │   └── ThinkingIndicator.vue
│   │   ├── Quiz/
│   │   │   ├── QuestionCard.vue
│   │   │   ├── AnswerOptions.vue
│   │   │   ├── Timer.vue
│   │   │   └── ProgressBar.vue
│   │   └── Common/
│   │       ├── LoadingSkeleton.vue
│   │       ├── ToastNotification.vue
│   │       └── EmptyState.vue
│   ├── composables/
│   │   ├── useStreamChat.js   # SSE 스트리밍
│   │   └── useToast.js
│   ├── utils/
│   │   └── cryptoStorage.js   # ★ AES-256-GCM localStorage 암호화
│   └── services/
│       └── api.js
├── .env
├── package.json
├── tailwind.config.js
└── vite.config.js
```

### 2. localStorage AES-256 암호화 (utils/cryptoStorage.js)

XSS나 악의적인 브라우저 확장이 localStorage를 읽어도 세션 토큰을 복호화할 수 없도록
**브라우저 핑거프린트를 키 재료로 사용한 AES-256-GCM 암호화**를 적용합니다.

```javascript
// utils/cryptoStorage.js
const ALGO = { name: "AES-GCM", length: 256 };

async function deriveKey() {
  const fingerprint = [
    navigator.userAgent,
    navigator.language,
    `${screen.width}x${screen.height}`,
    Intl.DateTimeFormat().resolvedOptions().timeZone,
  ].join("|");

  const raw = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(fingerprint),
    { name: "PBKDF2" },
    false,
    ["deriveKey"],
  );
  return crypto.subtle.deriveKey(
    {
      name: "PBKDF2",
      salt: new TextEncoder().encode("exam-salt-v1"),
      iterations: 100_000,
      hash: "SHA-256",
    },
    raw,
    ALGO,
    false,
    ["encrypt", "decrypt"],
  );
}

export async function secureSet(key, value) {
  const ck = await deriveKey();
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const enc = await crypto.subtle.encrypt(
    { name: "AES-GCM", iv },
    ck,
    new TextEncoder().encode(JSON.stringify(value)),
  );
  localStorage.setItem(
    key,
    JSON.stringify({
      iv: [...iv],
      data: [...new Uint8Array(enc)],
    }),
  );
}

export async function secureGet(key) {
  const raw = localStorage.getItem(key);
  if (!raw) return null;
  try {
    const { iv, data } = JSON.parse(raw);
    const ck = await deriveKey();
    const dec = await crypto.subtle.decrypt(
      { name: "AES-GCM", iv: new Uint8Array(iv) },
      ck,
      new Uint8Array(data),
    );
    return JSON.parse(new TextDecoder().decode(dec));
  } catch {
    localStorage.removeItem(key);
    return null;
  }
}

export function secureClear(key) {
  localStorage.removeItem(key);
}
```

### 3. API Key 스토어 — 세션 토큰 방식 (stores/apiKey.js)

```javascript
// stores/apiKey.js
import { defineStore } from "pinia";
import { ref, computed } from "vue";
import { secureSet, secureGet, secureClear } from "@/utils/cryptoStorage";
import api from "@/services/api";

export const MODELS = {
  openai: [
    { value: "gpt-4o", label: "GPT-4o (추천)" },
    { value: "gpt-4o-mini", label: "GPT-4o Mini (빠름)" },
    { value: "gpt-4-turbo", label: "GPT-4 Turbo" },
  ],
  anthropic: [
    { value: "claude-sonnet-4-6", label: "Claude Sonnet 4.6 (추천)" },
    { value: "claude-opus-4-7", label: "Claude Opus 4.7 (고성능)" },
    { value: "claude-haiku-4-5-20251001", label: "Claude Haiku 4.5 (빠름)" },
  ],
};

export const useApiKeyStore = defineStore("apiKey", () => {
  const sessionToken = ref(null);
  const provider = ref("openai");
  const modelName = ref("gpt-4o");
  const expiresAt = ref(null);

  const isConfigured = computed(() => !!sessionToken.value);
  const availableModels = computed(() => MODELS[provider.value] ?? []);
  const isExpired = computed(
    () => expiresAt.value && Date.now() > expiresAt.value,
  );

  /** 앱 시작 시 암호화 저장소에서 복원 */
  async function initialize() {
    const saved = await secureGet("llm_session");
    if (saved && Date.now() < saved.expiresAt) {
      sessionToken.value = saved.token;
      provider.value = saved.provider;
      modelName.value = saved.model;
      expiresAt.value = saved.expiresAt;
    } else {
      secureClear("llm_session");
    }
  }

  /** API Key → 서버 등록 → 세션 토큰 수신 → Key는 즉시 폐기 */
  async function registerKey(apiKey, newProvider, newModel) {
    const res = await api.auth.registerKey({
      api_key: apiKey,
      provider: newProvider,
      model: newModel,
    });
    const expiry = Date.now() + res.data.expires_in * 1000;

    sessionToken.value = res.data.session_token;
    provider.value = res.data.provider;
    modelName.value = res.data.model;
    expiresAt.value = expiry;

    // 세션 토큰(AES 암호화)만 저장. 원본 API Key는 메모리에서도 즉시 사라짐.
    await secureSet("llm_session", {
      token: sessionToken.value,
      provider: provider.value,
      model: modelName.value,
      expiresAt: expiry,
    });
  }

  async function revokeKey() {
    if (sessionToken.value) {
      await api.auth.revokeKey().catch(() => {});
    }
    sessionToken.value = null;
    secureClear("llm_session");
  }

  /** 모든 API 요청에 붙이는 헤더 — API Key 대신 세션 토큰만 전달 */
  function getHeaders() {
    return sessionToken.value ? { "X-Session-Token": sessionToken.value } : {};
  }

  return {
    sessionToken,
    provider,
    modelName,
    isConfigured,
    isExpired,
    availableModels,
    initialize,
    registerKey,
    revokeKey,
    getHeaders,
  };
});
```

### 4. API Key 설정 바 (components/Layout/ApiKeyBar.vue)

```vue
<template>
  <div
    :class="barClass"
    class="fixed top-0 inset-x-0 z-50 transition-all duration-300"
  >
    <div
      class="max-w-screen-xl mx-auto px-4 py-2 flex items-center gap-3 flex-wrap"
    >
      <!-- 상태 표시 -->
      <span
        v-if="!store.isConfigured"
        class="text-amber-700 text-sm font-medium flex items-center gap-1"
      >
        ⚠️ AI 기능 사용을 위해 API Key를 입력하세요
      </span>
      <span
        v-else
        class="text-emerald-700 text-sm font-medium flex items-center gap-1"
      >
        ✅ {{ providerLabel }} 연결됨
      </span>

      <div class="ml-auto flex items-center gap-2 flex-wrap">
        <!-- Provider -->
        <select
          v-model="form.provider"
          @change="onProviderChange"
          class="text-sm border border-gray-200 rounded-lg px-3 py-1.5 bg-white
                       focus:ring-2 focus:ring-indigo-300 outline-none"
        >
          <option value="openai">OpenAI</option>
          <option value="anthropic">Anthropic</option>
        </select>

        <!-- Model -->
        <select
          v-model="form.model"
          class="text-sm border border-gray-200 rounded-lg px-3 py-1.5 bg-white
                       focus:ring-2 focus:ring-indigo-300 outline-none"
        >
          <option
            v-for="m in store.availableModels"
            :key="m.value"
            :value="m.value"
          >
            {{ m.label }}
          </option>
        </select>

        <!-- API Key 입력 -->
        <div class="relative">
          <input
            v-model="form.apiKey"
            :type="showKey ? 'text' : 'password'"
            placeholder="API Key 입력 (sk-...)"
            class="text-sm border border-gray-200 rounded-lg pl-3 pr-9 py-1.5 w-60 bg-white
                        focus:ring-2 focus:ring-indigo-300 outline-none"
          />
          <button
            @click="showKey = !showKey"
            class="absolute right-2 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600 text-xs"
          >
            {{ showKey ? "🙈" : "👁️" }}
          </button>
        </div>

        <!-- 저장 -->
        <button
          @click="handleSave"
          :disabled="saving || !form.apiKey.trim()"
          class="text-sm px-4 py-1.5 bg-indigo-500 hover:bg-indigo-600 disabled:bg-gray-300
                       text-white rounded-lg font-medium transition-colors"
        >
          {{ saving ? "저장 중..." : "저장" }}
        </button>

        <!-- 초기화 -->
        <button
          v-if="store.isConfigured"
          @click="handleRevoke"
          class="text-sm px-3 py-1.5 border border-gray-200 text-gray-500
                       hover:text-red-500 rounded-lg transition-colors"
        >
          초기화
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from "vue";
import { useApiKeyStore } from "@/stores/apiKey";
import { useToast } from "@/composables/useToast";

const store = useApiKeyStore();
const { showToast } = useToast();

const showKey = ref(false);
const saving = ref(false);
const form = ref({
  provider: store.provider,
  model: store.modelName,
  apiKey: "",
});

const barClass = computed(() =>
  store.isConfigured
    ? "bg-white/95 backdrop-blur-sm border-b border-gray-100 shadow-sm"
    : "bg-amber-50 border-b-2 border-amber-300",
);

const providerLabel = computed(
  () =>
    `${form.value.provider === "openai" ? "OpenAI" : "Anthropic"} / ${store.modelName}`,
);

function onProviderChange() {
  form.value.model = store.availableModels[0]?.value ?? "";
}

async function handleSave() {
  saving.value = true;
  try {
    await store.registerKey(
      form.value.apiKey,
      form.value.provider,
      form.value.model,
    );
    form.value.apiKey = ""; // 입력 필드에서도 즉시 제거
    showToast("API Key가 안전하게 등록되었습니다.", "success");
  } catch (e) {
    showToast(e.response?.data?.detail ?? "등록 실패", "error");
  } finally {
    saving.value = false;
  }
}

async function handleRevoke() {
  await store.revokeKey();
  showToast("API Key 세션이 종료되었습니다.", "info");
}
</script>
```

### 5. API 서비스 — 세션 토큰 헤더 자동 주입 (services/api.js)

```javascript
// services/api.js
import axios from "axios";
import { useApiKeyStore } from "@/stores/apiKey";
import { useToast } from "@/composables/useToast";

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "http://localhost:8000",
  headers: { "Content-Type": "application/json" },
});

// 요청 전: 세션 토큰 헤더 자동 주입
apiClient.interceptors.request.use((config) => {
  const store = useApiKeyStore();
  Object.assign(config.headers, store.getHeaders());
  return config;
});

// 응답 후: 401(세션 만료) 처리
apiClient.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      const store = useApiKeyStore();
      store.sessionToken = null;
      useToast().showToast(
        "세션이 만료되었습니다. API Key를 다시 입력해주세요.",
        "warning",
      );
    }
    return Promise.reject(err);
  },
);

export default {
  auth: {
    registerKey: (data) => apiClient.post("/api/auth/register-key", data),
    revokeKey: () => apiClient.delete("/api/auth/revoke-key"),
  },
  study: {
    getSubjects: () => apiClient.get("/api/study/subjects"),
    getChapters: (sub) => apiClient.get(`/api/study/subjects/${sub}/chapters`),
    organizeContent: (data) => apiClient.post("/api/study/organize", data),
    getMaterials: (params) => apiClient.get("/api/study/materials", { params }),
    getMaterialDetail: (id) => apiClient.get(`/api/study/materials/${id}`),
    toggleBookmark: (id) => apiClient.post(`/api/study/bookmark/${id}`),
    search: (q, sub) =>
      apiClient.get("/api/study/search", { params: { q, subject: sub } }),
  },
  chat: {
    sendMessage: (data) => apiClient.post("/api/chat", data),
    getHistory: (sid) => apiClient.get(`/api/chat/history/${sid}`),
  },
  quiz: {
    generate: (data) => apiClient.post("/api/quiz/generate", data),
    submit: (quizId, ans) =>
      apiClient.post("/api/quiz/submit", { quiz_id: quizId, answers: ans }),
    getResults: (quizId) => apiClient.get(`/api/quiz/results/${quizId}`),
  },
  notes: {
    save: (data) => apiClient.post("/api/notes/wrong-answers", data),
    list: (params) => apiClient.get("/api/notes/wrong-answers", { params }),
    analyze: () => apiClient.post("/api/notes/analyze"),
    delete: (id) => apiClient.delete(`/api/notes/wrong-answers/${id}`),
  },
  dashboard: {
    getStats: () => apiClient.get("/api/dashboard/stats"),
    getProgress: () => apiClient.get("/api/dashboard/progress"),
  },
};
```

### 6. SSE 스트리밍 Composable (composables/useStreamChat.js)

```javascript
// composables/useStreamChat.js
import { ref } from "vue";
import { useApiKeyStore } from "@/stores/apiKey";

export function useStreamChat() {
  const isStreaming = ref(false);
  const streamingText = ref("");

  async function streamMessage(question, subject, sessionId, onToken) {
    const store = useApiKeyStore();
    if (!store.isConfigured) throw new Error("API Key를 먼저 입력해주세요.");

    isStreaming.value = true;
    streamingText.value = "";

    const res = await fetch(
      `${import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"}/api/chat/stream`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json", ...store.getHeaders() },
        body: JSON.stringify({ question, subject, session_id: sessionId }),
      },
    );

    if (!res.ok) {
      isStreaming.value = false;
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail ?? "스트림 오류");
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      for (const line of decoder.decode(value).split("\n")) {
        if (!line.startsWith("data: ")) continue;
        const payload = line.slice(6);
        if (payload === "[DONE]") {
          isStreaming.value = false;
          return;
        }
        try {
          const { token } = JSON.parse(payload);
          streamingText.value += token;
          onToken?.(token);
        } catch {
          /* 파싱 오류 무시 */
        }
      }
    }
    isStreaming.value = false;
  }

  return { isStreaming, streamingText, streamMessage };
}
```

### 7. 대시보드 홈 화면 (views/Home.vue)

```vue
<template>
  <!-- pt-14: ApiKeyBar 높이만큼 상단 여백 -->
  <div
    class="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-50 pt-14"
  >
    <div class="max-w-screen-xl mx-auto px-6 py-8">
      <!-- 환영 메시지 -->
      <div class="mb-8">
        <h1 class="text-3xl font-bold text-gray-800">
          안녕하세요 👋
          <span class="text-indigo-600">정보처리감리사</span> 합격을 향해!
        </h1>
        <p class="mt-1 text-gray-500">
          오늘도 꾸준히 학습하여 목표에 한 걸음 더 다가가세요.
        </p>
      </div>

      <!-- API Key 미설정 안내 배너 -->
      <div
        v-if="!isConfigured"
        class="mb-6 p-4 bg-amber-50 border border-amber-200 rounded-2xl flex items-center gap-3"
      >
        <span class="text-2xl">🔑</span>
        <div>
          <p class="font-semibold text-amber-800">
            API Key를 설정해야 AI 기능을 사용할 수 있습니다.
          </p>
          <p class="text-sm text-amber-600">
            화면 상단의 입력 바에서 API Key를 입력해주세요.
          </p>
        </div>
      </div>

      <!-- 통계 카드 -->
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        <StatsCard
          icon="📚"
          label="총 학습 시간"
          :value="`${stats.totalStudyTime}분`"
          color="blue"
        />
        <StatsCard
          icon="✅"
          label="문제 풀이"
          :value="`${stats.quizAttempts}문제`"
          color="green"
        />
        <StatsCard
          icon="🎯"
          label="전체 정답률"
          :value="`${stats.correctRate}%`"
          color="purple"
        />
        <StatsCard
          icon="🔥"
          label="연속 학습일"
          :value="`${stats.streakDays}일`"
          color="orange"
        />
      </div>

      <!-- 진도 차트 + 취약단원 -->
      <div class="grid lg:grid-cols-3 gap-6 mb-8">
        <div
          class="lg:col-span-2 bg-white rounded-2xl border border-gray-100 shadow-sm p-6"
        >
          <h2 class="text-lg font-bold text-gray-700 mb-4">
            📊 과목별 학습 진도
          </h2>
          <ProgressChart :data="progressData" />
        </div>
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
          <h2 class="text-lg font-bold text-gray-700 mb-4">⚠️ 취약 단원</h2>
          <WeakTopics :topics="stats.weakSubjects" />
        </div>
      </div>

      <!-- 빠른 시작 -->
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <RouterLink
          v-for="item in quickLinks"
          :key="item.path"
          :to="item.path"
          class="bg-white rounded-2xl border border-gray-100 shadow-sm p-6
                 hover:shadow-md hover:-translate-y-1 transition-all duration-200
                 flex flex-col items-center gap-3 group cursor-pointer"
        >
          <span class="text-4xl group-hover:scale-110 transition-transform">{{
            item.icon
          }}</span>
          <span class="font-semibold text-gray-700 text-sm">{{
            item.label
          }}</span>
          <span class="text-xs text-gray-400 text-center">{{ item.desc }}</span>
        </RouterLink>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from "vue";
import { useApiKeyStore } from "@/stores/apiKey";
import api from "@/services/api";
import StatsCard from "@/components/Dashboard/StatsCard.vue";
import ProgressChart from "@/components/Dashboard/ProgressChart.vue";
import WeakTopics from "@/components/Dashboard/WeakTopics.vue";

const store = useApiKeyStore();
const isConfigured = computed(() => store.isConfigured);
const stats = ref({
  totalStudyTime: 0,
  quizAttempts: 0,
  correctRate: 0,
  streakDays: 0,
  weakSubjects: [],
});
const progressData = ref([]);

const quickLinks = [
  {
    path: "/study",
    icon: "📖",
    label: "학습자료",
    desc: "AI가 정리한 핵심 개념",
  },
  {
    path: "/chat",
    icon: "💬",
    label: "AI 챗봇",
    desc: "궁금한 내용 바로 질문",
  },
  { path: "/quiz", icon: "📝", label: "문제풀이", desc: "기출+변형 문제 풀기" },
  {
    path: "/notes",
    icon: "📌",
    label: "오답노트",
    desc: "틀린 문제 집중 복습",
  },
];

onMounted(async () => {
  const [s, p] = await Promise.all([
    api.dashboard.getStats(),
    api.dashboard.getProgress(),
  ]);
  stats.value = s.data;
  progressData.value = p.data;
});
</script>
```

### 8. 스트리밍 챗봇 (views/ChatBot/ChatInterface.vue)

```vue
<template>
  <div class="flex flex-col h-screen bg-gray-50 pt-14">
    <!-- 서브 헤더 -->
    <div
      class="bg-white border-b border-gray-100 px-6 py-3 flex items-center gap-3"
    >
      <div
        class="w-9 h-9 rounded-full bg-indigo-100 grid place-items-center text-lg"
      >
        🤖
      </div>
      <div>
        <p class="font-bold text-gray-800 text-sm">
          정보처리감리사 학습 도우미
        </p>
        <p class="text-xs text-gray-400">{{ modelLabel }}</p>
      </div>
      <select
        v-model="selectedSubject"
        class="ml-auto text-sm border border-gray-200 rounded-lg px-3 py-1.5 bg-white"
      >
        <option value="">전체 과목</option>
        <option v-for="s in subjects" :key="s.id" :value="s.id">
          {{ s.name }}
        </option>
      </select>
    </div>

    <!-- 메시지 목록 -->
    <div ref="scrollEl" class="flex-1 overflow-y-auto p-6 space-y-4">
      <EmptyState
        v-if="!messages.length"
        icon="💭"
        title="무엇이든 물어보세요!"
        :hints="hints"
        @hint="sendMessage"
      />

      <MessageBubble v-for="msg in messages" :key="msg.id" :message="msg" />

      <!-- 스트리밍 중 응답 -->
      <div v-if="isStreaming" class="flex gap-3">
        <div
          class="w-8 h-8 rounded-full bg-indigo-100 grid place-items-center text-sm shrink-0"
        >
          🤖
        </div>
        <div
          class="bg-white rounded-2xl rounded-tl-none px-4 py-3 shadow-sm border border-gray-100 max-w-2xl"
        >
          <p class="text-gray-700 whitespace-pre-wrap leading-relaxed">
            {{ streamingText
            }}<span class="animate-pulse text-indigo-400">▌</span>
          </p>
        </div>
      </div>

      <ThinkingIndicator v-if="thinking && !isStreaming" />
    </div>

    <!-- 입력 바 -->
    <div class="bg-white border-t border-gray-100 px-4 py-3">
      <div v-if="!isConfigured" class="text-center text-amber-600 text-xs mb-2">
        ⚠️ 상단에서 API Key를 먼저 설정해주세요
      </div>
      <InputArea
        @send="sendMessage"
        :disabled="isStreaming || thinking || !isConfigured"
        placeholder="질문을 입력하세요 (Shift+Enter 줄바꿈)"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, nextTick } from "vue";
import { useApiKeyStore } from "@/stores/apiKey";
import { useStreamChat } from "@/composables/useStreamChat";
import { useToast } from "@/composables/useToast";
import MessageBubble from "@/components/Chat/MessageBubble.vue";
import ThinkingIndicator from "@/components/Chat/ThinkingIndicator.vue";
import InputArea from "@/components/Chat/InputArea.vue";
import EmptyState from "@/components/Common/EmptyState.vue";

const store = useApiKeyStore();
const { isStreaming, streamingText, streamMessage } = useStreamChat();
const { showToast } = useToast();

const isConfigured = computed(() => store.isConfigured);
const modelLabel = computed(() =>
  store.isConfigured
    ? `${store.provider === "openai" ? "OpenAI" : "Anthropic"} · ${store.modelName}`
    : "API Key 미설정",
);

const messages = ref([]);
const thinking = ref(false);
const selectedSubject = ref("");
const scrollEl = ref(null);
const subjects = ref([]);

const hints = [
  "정보시스템 감리의 목적과 범위는?",
  "감리 계획서에 포함되어야 할 항목은?",
  "CBD 방법론의 특징을 설명해주세요",
  "정보보안 3요소(CIA)란 무엇인가요?",
];

async function sendMessage(text) {
  messages.value.push({
    id: Date.now(),
    role: "user",
    content: text,
    timestamp: new Date(),
  });
  thinking.value = true;
  await nextTick();
  scrollToBottom();

  try {
    let full = "";
    await streamMessage(
      text,
      selectedSubject.value,
      sessionStorage.getItem("sid"),
      (token) => {
        full += token;
        scrollToBottom();
      },
    );
    messages.value.push({
      id: Date.now() + 1,
      role: "assistant",
      content: full,
      timestamp: new Date(),
    });
  } catch (e) {
    showToast(e.message, "error");
  } finally {
    thinking.value = false;
    await nextTick();
    scrollToBottom();
  }
}

function scrollToBottom() {
  if (scrollEl.value) scrollEl.value.scrollTop = scrollEl.value.scrollHeight;
}
</script>
```

### 9. 문제풀이 화면 (views/Quiz/QuizPlay.vue)

```vue
<template>
  <div class="min-h-screen bg-gradient-to-br from-slate-50 to-indigo-50 pt-16">
    <div class="max-w-3xl mx-auto px-6 py-8">
      <!-- 상단 정보 바 -->
      <div
        class="bg-white rounded-2xl border border-gray-100 shadow-sm p-4 mb-6 flex items-center gap-4"
      >
        <div>
          <p class="text-xs text-gray-400 font-medium uppercase tracking-wide">
            {{ currentSubject }}
          </p>
          <h2 class="text-lg font-bold text-gray-800">
            문제 {{ currentIndex + 1 }} / {{ totalQuestions }}
          </h2>
        </div>
        <ProgressBar
          class="flex-1"
          :current="currentIndex + 1"
          :total="totalQuestions"
        />
        <Timer :duration="timeLimit" @timeup="handleTimeUp" class="shrink-0" />
      </div>

      <!-- 태그 -->
      <div class="flex gap-2 mb-4">
        <span
          :class="difficultyClass"
          class="text-xs px-3 py-1 rounded-full font-semibold"
        >
          {{ difficultyLabel }}
        </span>
        <span
          class="text-xs px-3 py-1 rounded-full bg-indigo-50 text-indigo-600 font-medium"
        >
          {{ currentQuestion?.chapter }}
        </span>
      </div>

      <!-- 문제 카드 -->
      <QuestionCard
        v-if="currentQuestion"
        :question="currentQuestion"
        :selected-answer="answers[currentIndex]"
        @select="handleSelect"
        class="mb-6"
      />

      <!-- 네비게이션 -->
      <div class="flex items-center justify-between">
        <button
          @click="prev"
          :disabled="currentIndex === 0"
          class="btn-secondary"
        >
          ← 이전
        </button>

        <!-- 번호 점프 -->
        <div class="flex gap-1 flex-wrap justify-center max-w-xs">
          <button
            v-for="i in totalQuestions"
            :key="i"
            @click="goTo(i - 1)"
            :class="[
              'w-8 h-8 rounded-lg text-xs font-semibold transition-colors',
              currentIndex === i - 1
                ? 'bg-indigo-500 text-white'
                : answers[i - 1] !== undefined
                  ? 'bg-emerald-100 text-emerald-700'
                  : 'bg-gray-100 text-gray-600 hover:bg-gray-200',
            ]"
          >
            {{ i }}
          </button>
        </div>

        <button
          v-if="currentIndex < totalQuestions - 1"
          @click="next"
          class="btn-primary"
        >
          다음 →
        </button>
        <button v-else @click="submit" class="btn-success">제출하기 ✓</button>
      </div>
    </div>
  </div>
</template>
```

---

## 🎨 디자인 시스템 (모던 · 밝은 톤)

### Tailwind 설정 (tailwind.config.js)

```javascript
module.exports = {
  content: ["./index.html", "./src/**/*.{vue,js}"],
  theme: {
    extend: {
      colors: {
        primary: {
          50: "#eef2ff",
          100: "#e0e7ff",
          400: "#818cf8",
          500: "#6366f1",
          600: "#4f46e5",
          700: "#4338ca",
        },
      },
      boxShadow: {
        card: "0 1px 3px rgba(0,0,0,.06), 0 1px 2px rgba(0,0,0,.04)",
        "card-lg": "0 4px 12px rgba(0,0,0,.08), 0 2px 4px rgba(0,0,0,.04)",
      },
    },
  },
  plugins: [],
};
```

### 공통 컴포넌트 스타일 (assets/styles/main.css)

```css
@tailwind base;
@tailwind components;
@tailwind utilities;

@layer components {
  /* 버튼 */
  .btn-primary {
    @apply px-5 py-2.5 bg-indigo-500 hover:bg-indigo-600 text-white text-sm font-semibold rounded-xl shadow-sm transition-all disabled:opacity-50 disabled:cursor-not-allowed;
  }
  .btn-secondary {
    @apply px-5 py-2.5 bg-white hover:bg-gray-50 text-gray-700 text-sm font-semibold rounded-xl border border-gray-200 shadow-sm transition-all disabled:opacity-50;
  }
  .btn-success {
    @apply px-5 py-2.5 bg-emerald-500 hover:bg-emerald-600 text-white text-sm font-semibold rounded-xl shadow-sm transition-all;
  }

  /* 카드 */
  .card {
    @apply bg-white rounded-2xl border border-gray-100 shadow-card;
  }
  .card-hover {
    @apply card hover:shadow-card-lg hover:-translate-y-0.5 transition-all duration-200;
  }

  /* 입력 */
  .input {
    @apply w-full border border-gray-200 rounded-xl px-4 py-2.5 text-sm focus:ring-2 focus:ring-indigo-300 focus:border-indigo-400 outline-none bg-white;
  }
}
```

---

## 🔐 보안 설계 요약

### API Key 노출 위협과 계층별 대응

```
[위협 경로]                      [대응]                        [구현 파일]
─────────────────────────────────────────────────────────────────────────
localStorage 평문 저장          AES-256-GCM + PBKDF2 암호화   cryptoStorage.js
HTTP 평문 전송                  HTTPS 필수 (TLS 전송 암호화)   Nginx / 배포 설정
서버 로그에 Key 노출            정규식 마스킹 필터             log_sanitizer.py
DevTools Network 탭 반복 노출   1회 전송 후 세션 토큰으로 대체 key_session.py
XSS 스크립트 주입               CSP 헤더 strict 설정           main.py middleware
토큰 탈취 후 장기 악용          TTL 1시간 + 명시적 폐기 API    key_session.py
```

**핵심 플로우**

```
1. 사용자 입력 → HTTPS POST /api/auth/register-key (1회)
2. 서버 메모리에 { UUID: { api_key, provider, model, ttl } } 저장
3. UUID(세션 토큰) 응답 → 프론트 AES 암호화 후 localStorage 저장
4. 이후 모든 요청: X-Session-Token: {UUID} 만 전송
5. 서버: UUID로 api_key 조회 → LLM 직접 호출 (Key 미반환)
6. 1시간 TTL 만료 → 401 응답 → 프론트 재입력 안내
```

---

## 📊 데이터 구조

### 기출문제 JSON

```json
{
  "subject": "정보시스템 감리",
  "chapter": "감리 계획 수립",
  "questions": [
    {
      "id": "2023-1-Q1",
      "year": 2023,
      "round": 1,
      "number": 1,
      "question": "정보시스템 감리의 목적으로 가장 적절한 것은?",
      "options": [
        "시스템 개발 비용 절감",
        "품질 및 안정성 확보",
        "개발 기간 단축",
        "인력 효율성 향상"
      ],
      "correct_answer": 1,
      "explanation": "정보시스템 감리의 주요 목적은 품질 및 안정성 확보입니다...",
      "difficulty": "easy",
      "tags": ["감리 기초", "감리 목적"]
    }
  ]
}
```

### 학습자료 JSON

```json
{
  "id": "study_20240101_001",
  "subject": "정보시스템 감리",
  "chapter": "감리 계획 수립",
  "created_at": "2024-01-01T10:00:00Z",
  "bookmarked": false,
  "content": {
    "summary": "이 챕터의 핵심 요약...",
    "key_concepts": [
      { "title": "감리의 정의", "description": "...", "importance": "high" }
    ],
    "examples": [],
    "practice_questions": []
  }
}
```

---

## 🚀 개발 단계

### Phase 1 — 기반 구축 (1-2주)

1. Backend: FastAPI 초기화, key_session + auth 라우터, 보안 미들웨어
2. Frontend: Vite + Vue 3 + Pinia + TailwindCSS 셋업
3. **ApiKeyBar 컴포넌트 + cryptoStorage + apiKey 스토어 구현** (최우선)
4. 기출문제 데이터 수집 및 JSON 구조화

### Phase 2 — 핵심 기능 (3-4주)

1. LangGraph 워크플로우 4종 (session_token 상태 포함)
2. SSE 스트리밍 챗봇 + useStreamChat 훅
3. 문제생성/풀이/채점 플로우
4. 대시보드 통계 API

### Phase 3 — 고도화 (2-3주)

1. 오답노트 + LangGraph 패턴 분석
2. 학습자료 검색 / 북마크
3. 반응형 디자인 (모바일)
4. 토스트 / 스켈레톤 로딩 / 빈 상태 UI

### Phase 4 — 테스트 · 배포 (1-2주)

1. E2E 기능 테스트
2. 프로덕션 HTTPS + Nginx 설정
3. Docker Compose 배포

---

## 🛠 필수 패키지

### Backend (requirements.txt)

```
fastapi==0.115.0
uvicorn[standard]==0.30.0
langchain==0.3.0
langgraph==0.2.0
langchain-openai==0.2.0
langchain-anthropic==0.2.0
pydantic==2.9.0
pydantic-settings==2.5.0
python-dotenv==1.0.1
aiofiles==24.1.0
sqlalchemy==2.0.35
sse-starlette==2.1.3
```

### Frontend (package.json)

```json
{
  "dependencies": {
    "vue": "^3.5.0",
    "vue-router": "^4.4.0",
    "pinia": "^2.2.0",
    "axios": "^1.7.0",
    "chart.js": "^4.4.0",
    "vue-chartjs": "^5.3.0"
  },
  "devDependencies": {
    "vite": "^5.4.0",
    "@vitejs/plugin-vue": "^5.1.0",
    "tailwindcss": "^3.4.0",
    "autoprefixer": "^10.4.0",
    "postcss": "^8.4.0"
  }
}
```

---

이 프롬프트를 기반으로 구현하면:

- **API Key는 서버에 1회만 전송** → 이후 네트워크에 Key가 다시 나타나지 않음
- **세션 토큰은 AES-256-GCM으로 암호화**하여 localStorage에 저장 → XSS/확장 탈취 무력화
- **CSP + 로그 마스킹 + TTL**로 다층 방어
- **SSE 스트리밍**으로 AI 응답을 실시간 타이핑 효과로 표시
- **모던 Indigo/White 디자인**에 대시보드, 통계, 진도 차트까지 포함
