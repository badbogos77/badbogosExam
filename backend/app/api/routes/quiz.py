"""
[학습] app/api/routes/quiz.py — 퀴즈 생성/제출/결과/분석 엔드포인트

엔드포인트 목록:
  POST /api/quiz/generate  → LangGraph로 퀴즈 생성
  GET  /api/quiz/bank/count → 조건에 맞는 저장 문제 수
  POST /api/quiz/bank      → 저장 문제를 무작위로 골라 시험 만들기 (LLM 미사용)
  GET  /api/quiz/sessions  → 이전에 만든 퀴즈 묶음 목록
  GET  /api/quiz/sessions/{quiz_id} → 이전 퀴즈 다시 풀기
  POST /api/quiz/questions/delete   → 저장 문제 삭제
  POST /api/quiz/submit    → 답안 제출 및 채점
  GET  /api/quiz/results/{quiz_id} → 결과 조회
  POST /api/quiz/analyze   → 오답 패턴 분석 (LangGraph Analysis Agent)

퀴즈 세션 영속성:
  과거에는 _quiz_cache: dict(인메모리)를 사용했으나,
  서버 재시작 시 퀴즈가 사라져 제출이 불가능해지는 문제가 있었습니다.
  현재는 QuizSession 테이블(DB)에 저장해 서버 재시작 후에도 유지됩니다.
"""

from fastapi import APIRouter, HTTPException, Query
from app.services.langgraph_service import LangGraphService
from app.services.quiz_service import QuizService
from app.services import quiz_bank
from app.core.langgraph.nodes.validator import minimum_required
from app.models.schemas import (
    QuizGenerateRequest, QuizSubmitRequest, QuizBankRequest, QuestionDeleteRequest,
)
from app.models.database import SessionLocal, QuizSession, WrongAnswer

router = APIRouter(prefix="/api/quiz", tags=["quiz"])


def _save_quiz_session(quiz: dict, subject: str, chapter: str = None):
    """
    [학습] 퀴즈 세션을 DB에 저장합니다.

    db.merge(session) = id가 이미 존재하면 업데이트, 없으면 삽입합니다.
    (INSERT OR REPLACE 와 유사한 동작)
    동일한 quiz_id로 재생성 시 기존 데이터를 덮어씁니다.
    """
    db = SessionLocal()
    try:
        session = QuizSession(
            id=quiz["id"],
            subject=subject,
            chapter=chapter,
            questions=quiz["questions"],
            time_limit=quiz["time_limit"],
        )
        db.merge(session)   # upsert (없으면 insert, 있으면 update)
        db.commit()
    finally:
        db.close()


def _load_quiz_session(quiz_id: str):
    """
    [학습] DB에서 퀴즈 세션을 조회합니다.

    .first() = 첫 번째 결과만 반환 (없으면 None)
    응답 형식을 라우터가 기대하는 구조로 변환해 반환합니다.
    """
    db = SessionLocal()
    try:
        s = db.query(QuizSession).filter(QuizSession.id == quiz_id).first()
        if not s:
            return None
        return {
            "quiz": {"id": s.id, "questions": s.questions, "time_limit": s.time_limit},
            "subject": s.subject,
        }
    finally:
        db.close()


@router.post("/generate")
async def generate_quiz(req: QuizGenerateRequest):
    """
    [학습] LangGraph Quiz Generator로 퀴즈를 생성합니다.

    처리 흐름:
      1. LangGraphService.generate_quiz() → Quiz Generator 그래프 실행
      2. _save_quiz_session() → 생성된 퀴즈를 DB에 저장
      3. 클라이언트에 quiz_id, questions, time_limit 반환
         (요청보다 적게 만들었으면 warning 에 안내문)

    요청 수의 80% 미만만 만들면 저장하지 않고 원인이 담긴 502 를 반환합니다.
    time_limit = 생성된 문제 수 × 90초 (문제당 1분 30초)
    """
    svc = LangGraphService()
    quiz = await svc.generate_quiz(
        req.subject, req.chapter, req.num_questions, req.difficulty
    )
    requested, created = req.num_questions, len(quiz["questions"])
    if created < minimum_required(requested):
        reason = quiz["failure_reason"] or "유효한 문제가 부족합니다."
        raise HTTPException(
            502, f"문제를 충분히 만들지 못했습니다 (요청 {requested}개, 생성 {created}개). 원인: {reason}")
    # 서버 재시작 후에도 제출 가능하도록 DB에 영속화
    _save_quiz_session(quiz, req.subject, req.chapter)
    return {
        "quiz_id": quiz["id"],
        "questions": quiz["questions"],
        "time_limit": quiz["time_limit"],
        "warning": (f"요청한 {requested}문제 중 {created}문제만 만들었습니다."
                    if created < requested else None),
    }


@router.get("/bank/count")
async def count_saved_questions(
    subject: str = Query(...),
    chapter: str = Query(None),
    difficulty: str = Query(None),
):
    """조건에 맞는 저장 문제 수를 반환합니다 (같은 문제는 한 번만 셉니다)."""
    return {"count": len(quiz_bank.find_questions(subject, chapter, difficulty))}


@router.post("/bank")
async def start_saved_quiz(req: QuizBankRequest):
    """
    저장된 문제에서 무작위로 골라 시험을 만듭니다. LLM 을 호출하지 않습니다.
    요청보다 적으면 있는 만큼 출제하고 warning 에 안내합니다.
    """
    quiz = quiz_bank.pick_quiz(req.subject, req.chapter, req.difficulty, req.num_questions)
    if not quiz:
        raise HTTPException(404, "조건에 맞는 저장된 문제가 없습니다.")
    _save_quiz_session(quiz, req.subject, req.chapter)
    created = len(quiz["questions"])
    return {
        "quiz_id": quiz["id"],
        "questions": quiz["questions"],
        "time_limit": quiz["time_limit"],
        "warning": (f"저장된 문제가 {created}개라 {created}문제만 출제합니다."
                    if created < req.num_questions else None),
    }


@router.get("/sessions")
async def list_saved_quizzes(subject: str = Query(...)):
    """이전에 AI 가 만든 퀴즈 묶음 목록 (최신순)"""
    return quiz_bank.list_quizzes(subject)


@router.get("/sessions/{quiz_id}")
async def get_saved_quiz(quiz_id: str):
    """이전에 만든 퀴즈를 같은 문제 구성으로 다시 풉니다."""
    cached = _load_quiz_session(quiz_id)
    if not cached:
        raise HTTPException(404, "퀴즈를 찾을 수 없습니다.")
    quiz = cached["quiz"]
    return {"quiz_id": quiz["id"], "questions": quiz["questions"],
            "time_limit": quiz["time_limit"], "warning": None}


@router.post("/questions/delete")
async def delete_saved_question(req: QuestionDeleteRequest):
    """저장된 문제를 삭제합니다. 되돌릴 수 없습니다. 점수 기록과 오답노트는 남습니다."""
    removed = quiz_bank.delete_question(req.question)
    if not removed:
        raise HTTPException(404, "이미 삭제되었거나 저장되지 않은 문제입니다.")
    return {"removed": removed}


@router.post("/submit")
async def submit_answers(req: QuizSubmitRequest):
    """
    [학습] 퀴즈 답안을 제출하고 채점합니다.

    quiz_id로 DB에서 퀴즈를 찾아 채점합니다.
    QuizService.save_attempt() → 채점 결과 저장
    QuizService.save_wrong_answers() → 오답만 WrongAnswer 테이블에 저장
    """
    cached = _load_quiz_session(req.quiz_id)
    if not cached:
        raise HTTPException(404, "퀴즈 세션을 찾을 수 없습니다.")
    quiz = cached.get("quiz", {})
    subject = cached.get("subject", "unknown")
    questions = quiz.get("questions", [])
    # 푸는 동안 문제가 삭제되면 번호가 어긋나므로 채점하지 않습니다
    if len(req.answers) != len(questions):
        raise HTTPException(409, "문제 구성이 바뀌었습니다. 퀴즈를 다시 시작해 주세요.")

    svc = QuizService()
    result = svc.save_attempt(req.quiz_id, subject, questions, req.answers)
    svc.save_wrong_answers(questions, req.answers, subject)
    return result


@router.get("/results/{quiz_id}")
async def get_results(quiz_id: str):
    """DB에서 퀴즈 세션 데이터를 조회해 반환합니다."""
    cached = _load_quiz_session(quiz_id)
    if not cached:
        from fastapi import HTTPException
        raise HTTPException(404, "퀴즈 결과를 찾을 수 없습니다.")
    return cached


@router.post("/analyze")
async def analyze_wrong_answers(
    subject: str = Query(None, description="특정 과목만 분석 (없으면 전체)"),
):
    """
    [학습] LangGraph Analysis Agent로 오답 패턴을 분석합니다.

    Query(None, description=...) → URL 쿼리 파라미터 (?subject=audit)
    is_resolved==False → 아직 해결하지 않은 오답만 분석합니다.

    분석 결과:
      - patterns   : 오답 패턴 (과목별/유형별/키워드/원인)
      - weak_topics: 취약 주제 우선순위 목록
      - study_plan : 5일 집중 학습 계획 마크다운
    """
    db = SessionLocal()
    try:
        # 미해결 오답 조회 (선택적 과목 필터)
        q = db.query(WrongAnswer).filter(WrongAnswer.is_resolved == False)
        if subject:
            q = q.filter(WrongAnswer.subject == subject)
        wrong_answers = [
            {
                "subject": w.subject,
                "chapter": w.chapter,
                "question": w.question_text,
                "selected_answer": w.selected_answer,
                "correct_answer": w.correct_answer,
                "explanation": w.explanation,
                "source_label": w.source_label or "",
            }
            for w in q.order_by(WrongAnswer.created_at.desc()).all()
        ]
    finally:
        db.close()

    if not wrong_answers:
        return {
            "total_analyzed": 0,
            "patterns": [],
            "weak_topics": [],
            "study_plan": "분석할 오답 데이터가 없습니다. 퀴즈를 먼저 풀어주세요.",
        }

    svc = LangGraphService()
    result = await svc.analyze_wrong_answers(wrong_answers)
    return {
        "total_analyzed": len(wrong_answers),
        "patterns": result.get("patterns", []),
        "weak_topics": result.get("weak_topics", []),
        "study_plan": result.get("study_plan", ""),
    }
