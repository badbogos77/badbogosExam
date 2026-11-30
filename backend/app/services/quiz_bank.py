"""
app/services/quiz_bank.py — 저장된 퀴즈의 문제를 다시 사용하고 삭제하는 서비스

AI가 만든 퀴즈는 quiz_sessions 테이블에 남습니다.
이 모듈은 LLM을 호출하지 않고 그 문제를 다시 사용합니다.
"""

import random
import uuid

from app.core.langgraph.nodes.validator import question_key
from app.models.database import SessionLocal, QuizSession, QuizAttempt

# 저장 문제를 골라 만든 시험의 ID 접두사. 원본이 아니므로 문제 모음과 퀴즈 목록에서 뺍니다
BANK_PREFIX = "bank-"
SECONDS_PER_QUESTION = 90


def _is_usable(q) -> bool:
    """풀이와 채점이 가능한 형식인지 확인합니다 (내용의 정확성은 확인하지 않습니다)"""
    if not isinstance(q, dict):
        return False
    options, answer = q.get("options"), q.get("correct_answer")
    return (
        bool(question_key(q.get("question", "")))
        and isinstance(options, list) and len(options) == 4
        and type(answer) is int and 0 <= answer <= 3
    )


def _source_sessions(db, subject: str) -> list:
    """AI가 만든 원본 퀴즈를 최신순으로 반환합니다"""
    return (
        db.query(QuizSession)
        .filter(QuizSession.subject == subject, ~QuizSession.id.startswith(BANK_PREFIX))
        .order_by(QuizSession.created_at.desc())
        .all()
    )


def find_questions(subject: str, chapter: str = None, difficulty: str = None) -> list:
    """조건에 맞는 저장 문제를 반환합니다. 같은 문제는 가장 최근 것 하나만 남깁니다."""
    db = SessionLocal()
    try:
        found = {}
        for s in _source_sessions(db, subject):
            for q in s.questions or []:
                if not _is_usable(q):
                    continue
                if chapter and q.get("chapter") != chapter:
                    continue
                if difficulty and q.get("difficulty") != difficulty:
                    continue
                found.setdefault(question_key(q["question"]), q)
        return list(found.values())
    finally:
        db.close()


def pick_quiz(subject: str, chapter: str, difficulty: str, count: int):
    """저장 문제에서 무작위로 골라 새 퀴즈를 만듭니다. 맞는 문제가 없으면 None."""
    pool = find_questions(subject, chapter, difficulty)
    if not pool:
        return None
    questions = random.sample(pool, min(count, len(pool)))
    return {
        "id": f"{BANK_PREFIX}{uuid.uuid4()}",
        "questions": questions,
        "time_limit": len(questions) * SECONDS_PER_QUESTION,
    }


def list_quizzes(subject: str) -> list:
    """이전에 AI가 만든 퀴즈 묶음과 응시 기록 요약을 반환합니다."""
    db = SessionLocal()
    try:
        attempts = {}
        for a in db.query(QuizAttempt).order_by(QuizAttempt.created_at).all():
            # 응시 ID는 "퀴즈ID#임의값" (이전 기록은 퀴즈 ID 그대로)
            attempts.setdefault(a.id.split("#")[0], []).append(a)
        result = []
        for s in _source_sessions(db, subject):
            questions = s.questions or []
            if not questions:
                continue
            done = attempts.get(s.id, [])
            result.append({
                "quiz_id": s.id,
                "subject": s.subject,
                "chapter": s.chapter or "",
                "difficulty": questions[0].get("difficulty", "medium"),
                "count": len(questions),
                "preview": questions[0].get("question", ""),
                "created_at": s.created_at.isoformat(),
                "attempt_count": len(done),
                "last_score": done[-1].score if done else None,
            })
        return result
    finally:
        db.close()


def delete_question(question: str) -> int:
    """
    같은 문제를 저장된 모든 퀴즈에서 삭제하고, 삭제한 수를 반환합니다. 되돌릴 수 없습니다.
    문제가 하나도 남지 않은 퀴즈는 함께 삭제합니다. 점수 기록과 오답노트는 남깁니다.
    """
    key = question_key(question)
    if not key:
        return 0
    db = SessionLocal()
    try:
        removed = 0
        for s in db.query(QuizSession).all():
            questions = s.questions or []
            kept = [q for q in questions if question_key(q.get("question", "")) != key]
            if len(kept) == len(questions):
                continue
            removed += len(questions) - len(kept)
            if kept:
                s.questions = kept
                s.time_limit = len(kept) * SECONDS_PER_QUESTION
            else:
                db.delete(s)
        db.commit()
        return removed
    finally:
        db.close()
