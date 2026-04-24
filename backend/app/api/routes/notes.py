"""
[학습] app/api/routes/notes.py — 오답 노트 관리 엔드포인트

오답 노트(WrongAnswer)에 대한 CRUD + 분석 기능을 제공합니다.
퀴즈 제출 시 자동 생성되는 오답 노트를 관리하는 API입니다.

엔드포인트 목록:
  POST   /api/notes/wrong-answers                  → 오답 수동 추가
  GET    /api/notes/wrong-answers                  → 오답 목록 조회 (필터: 과목, 해결여부)
  POST   /api/notes/wrong-answers/{id}/detail      → LLM 상세 해설 생성
  PATCH  /api/notes/wrong-answers/{id}/important   → 중요 표시 토글
  DELETE /api/notes/wrong-answers/{id}             → 오답 삭제
  PATCH  /api/notes/wrong-answers/{id}/resolve     → 복습 완료 처리
  POST   /api/notes/analyze                        → 오답 패턴 분석
"""

from fastapi import APIRouter, Header, Query
from app.models.database import SessionLocal, WrongAnswer
from app.models.schemas import WrongAnswerCreate
from app.services.langgraph_service import LangGraphService
from app.services.llm_service import LLMService
from app.core.prompts.study_prompts import NOTES_DETAIL_PROMPT
from langchain_core.messages import HumanMessage
import uuid

router = APIRouter(prefix="/api/notes", tags=["notes"])


def _wa_to_dict(w: WrongAnswer) -> dict:
    """
    [학습] WrongAnswer ORM 객체를 JSON 직렬화 가능한 딕셔너리로 변환합니다.

    ORM 객체는 직접 JSON으로 반환할 수 없으므로 dict로 변환해야 합니다.
    w.created_at.isoformat() → datetime 객체를 "2024-01-01T12:00:00" 형식 문자열로 변환
    bool(w.is_important) → SQLite BOOLEAN이 0/1로 저장되므로 bool로 명시 변환
    """
    return {
        "id": w.id,
        "question_id": w.question_id,
        "subject": w.subject,
        "chapter": w.chapter,
        "question_text": w.question_text,
        "options": w.options or [],            # None이면 빈 리스트로 처리
        "selected_answer": w.selected_answer,
        "correct_answer": w.correct_answer,
        "explanation": w.explanation,
        "source_label": w.source_label or "",
        "key_summary": w.key_summary or "",
        "review_count": w.review_count,
        "is_resolved": w.is_resolved,
        "is_important": bool(w.is_important),  # 0/1 → False/True
        "created_at": w.created_at.isoformat(),
    }


@router.post("/wrong-answers")
async def save_wrong_answer(req: WrongAnswerCreate):
    """오답을 수동으로 추가합니다. (퀴즈 자동 저장과 별개)"""
    db = SessionLocal()
    try:
        wa = WrongAnswer(
            id=str(uuid.uuid4()),
            question_id=req.question_id,
            subject=req.subject,
            chapter=req.chapter,
            question_text=req.question_text,
            selected_answer=req.selected_answer,
            correct_answer=req.correct_answer,
            explanation=req.explanation,
        )
        db.add(wa)
        db.commit()
        return {"id": wa.id}
    finally:
        db.close()


@router.get("/wrong-answers")
async def list_wrong_answers(
    subject: str = Query(None),         # 과목 필터 (없으면 전체)
    is_resolved: bool = Query(False),   # 기본: 미해결 오답만 조회
):
    """
    [학습] 오답 목록을 조회합니다.

    Query 파라미터:
      GET /api/notes/wrong-answers?subject=audit&is_resolved=false
    .order_by(WrongAnswer.created_at.desc()) → 최신 순 정렬
    """
    db = SessionLocal()
    try:
        q = db.query(WrongAnswer).filter(WrongAnswer.is_resolved == is_resolved)
        if subject:
            q = q.filter(WrongAnswer.subject == subject)
        items = q.order_by(WrongAnswer.created_at.desc()).all()
        return [_wa_to_dict(w) for w in items]
    finally:
        db.close()


@router.post("/wrong-answers/{note_id}/detail")
async def get_note_detail(
    note_id: str,
    x_session_token: str = Header(..., alias="X-Session-Token"),
):
    """
    [학습] LLM을 사용해 오답 문제의 상세 해설을 생성합니다.

    NOTES_DETAIL_PROMPT에 오답 데이터를 채워 LLM에게 전달합니다.
    LLM은 왜 틀렸는지, 핵심 개념은 무엇인지, 유사 문제는 무엇인지를 마크다운으로 답합니다.
    응답에는 note_id와 원본 오답 데이터도 함께 포함합니다.
    """
    db = SessionLocal()
    try:
        wa = db.query(WrongAnswer).filter(WrongAnswer.id == note_id).first()
        if not wa:
            from fastapi import HTTPException
            raise HTTPException(404, "오답 노트를 찾을 수 없습니다.")
        note_data = {
            "subject": wa.subject,
            "chapter": wa.chapter,
            "question_text": wa.question_text,
            "selected_answer": wa.selected_answer,
            "correct_answer": wa.correct_answer,
            "explanation": wa.explanation or "",
        }
    finally:
        db.close()

    # [학습] DB 세션을 닫은 후 LLM 호출 (세션을 오래 열어두지 않음)
    svc = LLMService()
    llm = svc.get_llm(x_session_token)
    prompt = NOTES_DETAIL_PROMPT.format(**note_data)   # 딕셔너리 언패킹으로 format 적용
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    return {
        "note_id": note_id,
        "detail_markdown": response.content,
        **note_data,   # note_data 딕셔너리를 펼쳐서 포함
    }


@router.patch("/wrong-answers/{note_id}/important")
async def toggle_important(note_id: str):
    """
    [학습] 중요 표시를 토글합니다 (켜기/끄기 번갈아 전환).

    not bool(wa.is_important) → 현재 값의 반대값으로 설정
    SQLite에서 BOOLEAN은 0/1로 저장되므로 bool() 변환이 필요합니다.
    """
    db = SessionLocal()
    try:
        wa = db.query(WrongAnswer).filter(WrongAnswer.id == note_id).first()
        if not wa:
            from fastapi import HTTPException
            raise HTTPException(404, "오답 노트를 찾을 수 없습니다.")
        wa.is_important = not bool(wa.is_important)
        db.commit()
        return {"id": note_id, "is_important": wa.is_important}
    finally:
        db.close()


@router.post("/analyze")
async def analyze_wrong_patterns(
    x_session_token: str = Header(..., alias="X-Session-Token"),
    subject: str = Query(None),
):
    """
    [학습] 미해결 오답을 분석해 패턴, 취약 주제, 학습 계획을 반환합니다.

    /api/quiz/analyze와 동일한 기능이지만 notes 라우터에 있어 오답 노트 페이지에서 직접 호출합니다.
    """
    db = SessionLocal()
    try:
        q = db.query(WrongAnswer).filter(WrongAnswer.is_resolved == False)
        if subject:
            q = q.filter(WrongAnswer.subject == subject)
        items = q.order_by(WrongAnswer.created_at.desc()).all()
        wrong_list = [
            {
                "subject": w.subject,
                "chapter": w.chapter,
                "question": w.question_text,
                "selected_answer": w.selected_answer,
                "correct_answer": w.correct_answer,
                "explanation": w.explanation or "",
                "source_label": w.source_label or "",
            }
            for w in items
        ]
    finally:
        db.close()

    if not wrong_list:
        return {
            "total_analyzed": 0,
            "patterns": [],
            "weak_topics": [],
            "study_plan": "분석할 오답 데이터가 없습니다. 퀴즈를 먼저 풀어주세요.",
        }

    svc = LangGraphService()
    result = await svc.analyze_wrong_answers(wrong_list, x_session_token)
    return {
        "total_analyzed": len(wrong_list),
        "patterns": result.get("patterns", []),
        "weak_topics": result.get("weak_topics", []),
        "study_plan": result.get("study_plan", ""),
    }


@router.delete("/wrong-answers/{note_id}")
async def delete_wrong_answer(note_id: str):
    """오답 노트를 삭제합니다. 존재하지 않으면 그냥 성공 반환합니다."""
    db = SessionLocal()
    try:
        wa = db.query(WrongAnswer).filter(WrongAnswer.id == note_id).first()
        if wa:
            db.delete(wa)
            db.commit()
        return {"message": "삭제됨"}
    finally:
        db.close()


@router.patch("/wrong-answers/{note_id}/resolve")
async def resolve_wrong_answer(note_id: str):
    """
    [학습] 오답 노트를 복습 완료(resolve)로 처리합니다.

    is_resolved=True로 변경하고 review_count를 1 증가시킵니다.
    복습 완료된 오답은 목록에서 기본적으로 숨겨집니다 (is_resolved=False 필터 기본값).
    """
    db = SessionLocal()
    try:
        wa = db.query(WrongAnswer).filter(WrongAnswer.id == note_id).first()
        if wa:
            wa.is_resolved = True
            wa.review_count += 1
            db.commit()
        return {"message": "완료 처리됨"}
    finally:
        db.close()
