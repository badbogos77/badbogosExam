from app.models.database import SessionLocal, QuizAttempt, WrongAnswer
from typing import List
import uuid


class QuizService:
    def save_attempt(
        self,
        quiz_id: str,
        subject: str,
        questions: List[dict],
        answers: List[dict],
        time_spent: int = 0,
    ) -> dict:
        db = SessionLocal()
        try:
            correct = sum(
                1 for q, a in zip(questions, answers)
                if a.get("selected") == q.get("correct_answer")
            )
            attempt = QuizAttempt(
                id=quiz_id,
                subject=subject,
                difficulty=questions[0].get("difficulty", "medium") if questions else "medium",
                total_questions=len(questions),
                correct_count=correct,
                score=round(correct / len(questions) * 100, 1) if questions else 0,
                time_spent=time_spent,
            )
            db.add(attempt)
            db.commit()
            return {"quiz_id": quiz_id, "correct": correct, "total": len(questions), "score": attempt.score}
        finally:
            db.close()

    def save_wrong_answers(self, questions: List[dict], answers: List[dict], subject: str):
        db = SessionLocal()
        try:
            for q, a in zip(questions, answers):
                if a.get("selected") != q.get("correct_answer"):
                    wa = WrongAnswer(
                        id=str(uuid.uuid4()),
                        question_id=q.get("id", str(uuid.uuid4())),
                        subject=subject,
                        chapter=q.get("chapter", ""),
                        question_text=q.get("question", ""),
                        options=q.get("options", []),
                        selected_answer=a.get("selected", -1),
                        correct_answer=q.get("correct_answer", 0),
                        explanation=q.get("explanation", ""),
                        source_label=q.get("source_label", ""),
                        key_summary=q.get("key_summary", ""),
                    )
                    db.add(wa)
            db.commit()
        finally:
            db.close()
