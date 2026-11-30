"""측정용 서버. 앱 코드를 바꾸지 않고 LLM 호출을 JSONL로 기록한다.

bench_run.py가 시나리오마다 새로 실행한다. 임시 DB를 쓰고 127.0.0.1에만 바인딩하며,
외부 서비스(Tavily, LangSmith)는 끈다. backend/venv 의 파이썬으로 실행해야 한다.
"""

import argparse
import json
import os
import sys
import threading
import time
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--repo", required=True)
parser.add_argument("--db", required=True)
parser.add_argument("--calls", required=True)
parser.add_argument("--port", type=int, required=True)
parser.add_argument("--seed", help="오답노트 초기 데이터가 담긴 scenarios.json")
parser.add_argument("--fake", action="store_true", help="GPU 없이 가짜 LLM으로 실행")
args = parser.parse_args()


def exit_with_parent(parent=os.getppid()):
    """측정 프로세스가 강제 종료돼도 서버가 남아 GPU를 쓰지 않게 한다."""
    while os.getppid() == parent:
        time.sleep(1)
    os._exit(1)


threading.Thread(target=exit_with_parent, daemon=True).start()

repo = Path(args.repo).resolve()
backend = repo / "backend"
calls_path = Path(args.calls).resolve()
db_path = Path(args.db).resolve()
seed_path = Path(args.seed).resolve() if args.seed else None

# app 모듈을 임포트하기 전에 설정해야 한다 (.env 보다 환경변수가 우선한다)
os.environ.update(
    DATABASE_URL=f"sqlite:///{db_path}",
    LANGCHAIN_TRACING_V2="false",
    LANGSMITH_API_KEY="",
    LANGCHAIN_API_KEY="",
    TAVILY_API_KEY="",
)
os.chdir(backend)
sys.path.insert(0, str(backend))

import uvicorn
from langchain_core.callbacks import BaseCallbackHandler

from app.main import app
from app.models import database
from app.services.llm_service import LLMService


def clean(text):
    """기록에 로컬 경로(사용자 이름 포함)가 남지 않게 한다."""
    return str(text).replace(str(repo), "<repo>").replace(str(Path.home()), "~")


class Recorder(BaseCallbackHandler):
    def __init__(self, label, has_format):
        self.label, self.has_format, self.runs = label, has_format, {}

    def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs):
        prompt = "\n\n".join(str(m.content) for m in messages[0])
        self.runs[run_id] = (time.monotonic(), prompt)

    def _write(self, run_id, extra):
        start, prompt = self.runs.pop(run_id, (time.monotonic(), ""))
        row = {"label": self.label, "format": self.has_format,
               "seconds": round(time.monotonic() - start, 1), "prompt": clean(prompt), **extra}
        with calls_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def on_llm_end(self, response, *, run_id, **kwargs):
        message = response.generations[0][0].message
        meta = message.response_metadata
        self._write(run_id, {
            "response": clean(message.content),
            "done_reason": meta.get("done_reason"),
            "prompt_tokens": meta.get("prompt_eval_count"),
            "output_tokens": meta.get("eval_count"),
        })

    def on_llm_error(self, error, *, run_id, **kwargs):
        self._write(run_id, {"error": clean(f"{type(error).__name__}: {error}")})


def fake_llm(caller):
    """파이프라인 점검용. 단계별로 정해진 답을 돌려준다."""
    from langchain_core.language_models.fake_chat_models import FakeListChatModel

    question = {"question": "가짜 문제", "options": ["가", "나", "다", "라"], "explanation": "가짜 해설 (2019년)",
                "answer_text": "나", "correct_answer": 1, "source_label": "기출 변형", "key_summary": "요약"}
    metric = {"score": 0.5, "unsupported_claims": [], "supported_evidence": [], "useful_snippets": [],
              "irrelevant_reason": "", "covered_aspects": [], "missing_aspects": [], "assessment": "점검"}
    evaluation = {key: metric for key in ("hallucination", "document_relevance", "answer_relevance")}
    replies = {
        "create_question_variations": {"questions": [question] * 5},
        "add_practice_examples": {"examples": [{"question": "q", "answer": "a"}] * 3},
        "extract_key_concepts": {"concepts": [f"개념 {i}" for i in range(1, 6)]},
        "identify_weak_topics": {"weak_topics": ["[db] 정규화 — 점검"]},
        "evaluate_study_content": evaluation,
    }
    if caller == "add_detailed_explanations":
        reply = "[]"
    elif caller in replies:
        reply = json.dumps(replies[caller], ensure_ascii=False)
    else:
        reply = "- 가짜 응답 항목입니다. 충분히 긴 문장입니다."
    return FakeListChatModel(responses=[reply])


_original = LLMService.get_llm


def recording_get_llm(self, *a, **kw):
    caller = sys._getframe(1).f_code.co_name
    llm = fake_llm(caller) if args.fake else _original(self, *a, **kw)
    llm.callbacks = [Recorder(f"{caller}|{kw.get('run_name') or ''}", bool(getattr(llm, "format", None)))]
    return llm


LLMService.get_llm = recording_get_llm

if seed_path:
    database.init_db()
    session = database.SessionLocal()
    for row in json.loads(seed_path.read_text(encoding="utf-8"))["seed_notes"]:
        session.merge(database.WrongAnswer(**row))
    session.commit()
    session.close()

# PDF 읽기 시간이 측정에 섞이지 않게 서버가 요청을 받기 전에 미리 읽는다
from app.services import pdf_service

if preload := getattr(pdf_service, "preload", None):
    preload()
else:
    for pdf in pdf_service.PDF_META:
        pdf_service._load_pdf_text(pdf["filename"])

uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
