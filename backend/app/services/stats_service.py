"""
[학습] app/services/stats_service.py — 대시보드 통계 집계 서비스

SQLAlchemy의 집계 함수(func.count, func.avg, func.sum)를 사용해
퀴즈 통계를 계산합니다.

SQLAlchemy func 사용법:
  from sqlalchemy import func
  db.query(func.count(Model.id)).scalar()  → 단일 값 반환 (int)
  db.query(func.avg(Model.score)).scalar() → 단일 값 반환 (float 또는 None)
  .scalar() = 결과가 하나인 쿼리에서 값만 추출합니다
"""

from app.models.database import SessionLocal, QuizAttempt, WrongAnswer
from sqlalchemy import func


class StatsService:
    def get_stats(self) -> dict:
        """
        [학습] 대시보드 상단 통계 4가지를 계산합니다.

        SQLAlchemy 쿼리 설명:
          func.count(QuizAttempt.id)     → SELECT COUNT(id)
          func.avg(QuizAttempt.score)    → SELECT AVG(score)
          func.sum(QuizAttempt.time_spent) → SELECT SUM(time_spent)

        오답 과목 분석:
          .group_by(WrongAnswer.subject)  → 과목별 그룹화
          .order_by(... .desc())          → 오답 많은 순 정렬
          .limit(3)                       → 상위 3개만
          is_resolved == False            → 아직 해결 안 된 오답만 포함

        time_spent는 초 단위이므로 // 60으로 분 단위로 변환합니다.
        """
        db = SessionLocal()
        try:
            # 총 응시 횟수 (None이면 0으로 처리)
            total_attempts = db.query(func.count(QuizAttempt.id)).scalar() or 0
            # 평균 점수
            avg_score = db.query(func.avg(QuizAttempt.score)).scalar() or 0.0
            # 총 학습 시간 (초)
            total_time = db.query(func.sum(QuizAttempt.time_spent)).scalar() or 0

            # [학습] 복잡한 집계 쿼리: 과목별 미해결 오답 수 상위 3개
            wrong_subjects = (
                db.query(WrongAnswer.subject, func.count(WrongAnswer.id).label("cnt"))
                .filter(WrongAnswer.is_resolved == False)   # 미해결 오답만
                .group_by(WrongAnswer.subject)              # 과목별 그룹
                .order_by(func.count(WrongAnswer.id).desc()) # 오답 많은 순
                .limit(3)
                .all()
            )

            return {
                "total_study_time": total_time // 60,    # 초 → 분 변환
                "quiz_attempts": total_attempts,
                "correct_rate": round(avg_score, 1),
                "streak_days": 0,                        # 미구현 (항상 0)
                "weak_subjects": [r.subject for r in wrong_subjects],
            }
        finally:
            db.close()

    def get_progress(self) -> list:
        """
        [학습] 과목별 평균 점수를 계산해 진행 현황을 반환합니다.

        6개 과목을 순회하면서 각 과목의 평균 점수를 조회합니다.
        .filter(QuizAttempt.subject == s["id"]) → 특정 과목만 필터링
        응시 기록이 없으면 .scalar()가 None을 반환 → 0으로 처리합니다.
        """
        # 6개 과목 정의 (id는 DB 저장값, name은 표시용)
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
                # 과목별 평균 점수 조회
                avg = (
                    db.query(func.avg(QuizAttempt.score))
                    .filter(QuizAttempt.subject == s["id"])
                    .scalar()
                ) or 0
                result.append({"subject": s["name"], "progress": round(avg, 1)})
            return result
        finally:
            db.close()
