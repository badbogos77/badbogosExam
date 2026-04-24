"""
[학습] app/services/quiz_service.py — 퀴즈 채점 및 오답 저장 서비스

퀴즈를 제출받아 채점하고 결과를 DB에 저장합니다.
오답인 문제는 WrongAnswer 테이블에 별도로 저장합니다.

DB 세션 관리 패턴:
  try/finally 로 반드시 db.close()를 호출합니다.
  예외가 발생해도 세션이 닫혀 연결 풀이 고갈되지 않습니다.
"""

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
        """
        [학습] 퀴즈 응시 결과를 채점하고 DB에 저장합니다.

        zip(questions, answers) = 두 리스트를 쌍으로 묶어 순회합니다.
        (문제1, 답안1), (문제2, 답안2), ...

        채점 로직:
          a.get("selected") == q.get("correct_answer") → 정답이면 1, 아니면 0
          sum() 으로 전체 정답 개수를 계산합니다.

        score = correct / total * 100 (소수점 1자리)
        """
        db = SessionLocal()
        try:
            # 정답 개수 계산: 선택한 답의 인덱스가 correct_answer와 일치하면 정답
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
            db.commit()   # 명시적 커밋으로 DB에 반영
            return {"quiz_id": quiz_id, "correct": correct, "total": len(questions), "score": attempt.score}
        finally:
            db.close()

    def save_wrong_answers(self, questions: List[dict], answers: List[dict], subject: str):
        """
        [학습] 오답인 문제를 WrongAnswer 테이블에 저장합니다.

        정답 인덱스와 선택한 답이 다른 경우만 저장합니다.
        각 오답마다 새로운 UUID를 생성합니다.

        source_label, key_summary = LangGraph가 생성한 문제에 포함된 메타데이터
          - source_label: "2024년 제25회 기출 변형" 등 출처 표시
          - key_summary: 이 문제가 테스트하는 핵심 개념 요약
        """
        db = SessionLocal()
        try:
            for q, a in zip(questions, answers):
                # 오답인 경우만 저장 (정답이면 건너뜀)
                if a.get("selected") != q.get("correct_answer"):
                    wa = WrongAnswer(
                        id=str(uuid.uuid4()),
                        question_id=q.get("id", str(uuid.uuid4())),
                        subject=subject,
                        chapter=q.get("chapter", ""),
                        question_text=q.get("question", ""),
                        options=q.get("options", []),
                        selected_answer=a.get("selected", -1),   # -1 = 미선택
                        correct_answer=q.get("correct_answer", 0),
                        explanation=q.get("explanation", ""),
                        source_label=q.get("source_label", ""),
                        key_summary=q.get("key_summary", ""),
                    )
                    db.add(wa)
            db.commit()   # 모든 오답을 한 번에 커밋 (트랜잭션 효율화)
        finally:
            db.close()
