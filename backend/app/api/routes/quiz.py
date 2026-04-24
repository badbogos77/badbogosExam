from fastapi import APIRouter, Header, Query
from app.services.langgraph_service import LangGraphService
from app.services.quiz_service import QuizService
from app.models.schemas import QuizGenerateRequest, QuizSubmitRequest
from app.models.database import SessionLocal, QuizSession, WrongAnswer

router = APIRouter(prefix="/api/quiz", tags=["quiz"])


def _save_quiz_session(quiz: dict, subject: str, chapter: str = None):
    db = SessionLocal()
    try:
        session = QuizSession(
            id=quiz["id"],
            subject=subject,
            chapter=chapter,
            questions=quiz["questions"],
            time_limit=quiz["time_limit"],
        )
        db.merge(session)
        db.commit()
    finally:
        db.close()


def _load_quiz_session(quiz_id: str):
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
async def generate_quiz(
    req: QuizGenerateRequest,
    x_session_token: str = Header(..., alias="X-Session-Token"),
):
    svc = LangGraphService()
    quiz = await svc.generate_quiz(
        req.subject, req.chapter, req.num_questions, req.difficulty, x_session_token
    )
    _save_quiz_session(quiz, req.subject, req.chapter)
    return {
        "quiz_id": quiz["id"],
        "questions": quiz["questions"],
        "time_limit": quiz["time_limit"],
    }


@router.post("/submit")
async def submit_answers(req: QuizSubmitRequest):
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
    cached = _load_quiz_session(quiz_id)
    if not cached:
        from fastapi import HTTPException
        raise HTTPException(404, "퀴즈 결과를 찾을 수 없습니다.")
    return cached


@router.post("/analyze")
async def analyze_wrong_answers(
    x_session_token: str = Header(..., alias="X-Session-Token"),
    subject: str = Query(None, description="특정 과목만 분석 (없으면 전체)"),
):
    """LangGraph Analysis Agent로 오답 패턴 분석 및 학습 계획 생성"""
    db = SessionLocal()
    try:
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
    result = await svc.analyze_wrong_answers(wrong_answers, x_session_token)
    return {
        "total_analyzed": len(wrong_answers),
        "patterns": result.get("patterns", []),
        "weak_topics": result.get("weak_topics", []),
        "study_plan": result.get("study_plan", ""),
    }
