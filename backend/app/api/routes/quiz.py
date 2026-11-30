"""
[학습] app/api/routes/quiz.py — 퀴즈 생성/제출/결과/분석 엔드포인트

엔드포인트 목록:
  POST /api/quiz/generate  → LangGraph로 퀴즈 생성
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
from app.core.langgraph.nodes.validator import minimum_required
from app.models.schemas import QuizGenerateRequest, QuizSubmitRequest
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
        from fastapi import HTTPException
        raise HTTPException(404, "퀴즈 세션을 찾을 수 없습니다.")
    quiz = cached.get("quiz", {})
    subject = cached.get("subject", "unknown")
    questions = quiz.get("questions", [])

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
