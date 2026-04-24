from app.models.database import SessionLocal, QuizAttempt, WrongAnswer
from sqlalchemy import func


class StatsService:
    def get_stats(self) -> dict:
        db = SessionLocal()
        try:
            total_attempts = db.query(func.count(QuizAttempt.id)).scalar() or 0
            avg_score = db.query(func.avg(QuizAttempt.score)).scalar() or 0.0
            total_time = db.query(func.sum(QuizAttempt.time_spent)).scalar() or 0

            wrong_subjects = (
                db.query(WrongAnswer.subject, func.count(WrongAnswer.id).label("cnt"))
                .filter(WrongAnswer.is_resolved == False)
                .group_by(WrongAnswer.subject)
                .order_by(func.count(WrongAnswer.id).desc())
                .limit(3)
                .all()
            )

            return {
                "total_study_time": total_time // 60,
                "quiz_attempts": total_attempts,
                "correct_rate": round(avg_score, 1),
                "streak_days": 0,
                "weak_subjects": [r.subject for r in wrong_subjects],
            }
        finally:
            db.close()

    def get_progress(self) -> list:
        subjects = [
            {"id": "audit",       "name": "정보시스템 감리"},
            {"id": "biz_plan",    "name": "사업계획"},
            {"id": "system_arch", "name": "시스템구조"},
            {"id": "sw_eng",      "name": "소프트웨어 공학"},
            {"id": "security",    "name": "보안"},
            {"id": "db",          "name": "데이터베이스"},
        ]
        db = SessionLocal()
        try:
            result = []
            for s in subjects:
                avg = (
                    db.query(func.avg(QuizAttempt.score))
                    .filter(QuizAttempt.subject == s["id"])
                    .scalar()
                ) or 0
                result.append({"subject": s["name"], "progress": round(avg, 1)})
            return result
        finally:
            db.close()
