"""
[학습] app/services/quiz_service.py — 퀴즈 채점 및 오답 저장 서비스

퀴즈를 제출받아 채점하고 결과를 DB에 저장합니다.
오답인 문제는 WrongAnswer 테이블에 별도로 저장합니다.

DB 세션 관리 패턴:
  try/finally 로 반드시 db.close()를 호출합니다.
  예외가 발생해도 세션이 닫혀 연결 풀이 고갈되지 않습니다.
"""

from app.models.database import SessionLocal, QuizAttempt, WrongAnswer
from app.core.langgraph.nodes.validator import question_key
from datetime import datetime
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
                id=f"{quiz_id}#{uuid.uuid4().hex[:8]}",   # 같은 퀴즈를 다시 풀 수 있게 응시마다 새 ID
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
        같은 과목에 같은 문제의 오답이 이미 있으면 새로 만들지 않고 갱신합니다.
        (완료 처리한 오답을 다시 틀리면 미완료로 되돌립니다. 중요 표시와 복습 횟수는 유지)

        source_label, key_summary = LangGraph가 생성한 문제에 포함된 메타데이터
          - source_label: "2024년 제25회 기출 변형" 등 출처 표시
          - key_summary: 이 문제가 테스트하는 핵심 개념 요약
        """
        db = SessionLocal()
        try:
            # 문제 키 → 기존 오답. 같은 문제가 여러 건이면 미완료이면서 최신인 것을 고릅니다
            rows = (
                db.query(WrongAnswer)
                .filter(WrongAnswer.subject == subject)
                .order_by(WrongAnswer.is_resolved, WrongAnswer.created_at.desc())
                .all()
            )
            saved = {}
            for row in rows:
                saved.setdefault(question_key(row.question_text), row)

            for q, a in zip(questions, answers):
                # 오답인 경우만 저장 (정답이면 건너뜀)
                if a.get("selected") == q.get("correct_answer"):
                    continue
                key = question_key(q.get("question", ""))
                wa = saved.get(key)
                if wa is None:
                    wa = WrongAnswer(id=str(uuid.uuid4()), subject=subject)
                    db.add(wa)
                    saved[key] = wa
                wa.question_id = q.get("id", str(uuid.uuid4()))
                wa.chapter = q.get("chapter", "")
                wa.question_text = q.get("question", "")
                wa.options = q.get("options", [])
                wa.selected_answer = a.get("selected", -1)   # -1 = 미선택
                wa.correct_answer = q.get("correct_answer", 0)
                wa.explanation = q.get("explanation", "")
                wa.source_label = q.get("source_label", "")
                wa.key_summary = q.get("key_summary", "")
                wa.is_resolved = False
                wa.created_at = datetime.utcnow()   # 최근에 틀린 문제가 위에 오도록
            db.commit()   # 모든 오답을 한 번에 커밋 (트랜잭션 효율화)
        finally:
            db.close()
