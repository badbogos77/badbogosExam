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
    return {
        "id": w.id,
        "question_id": w.question_id,
        "subject": w.subject,
        "chapter": w.chapter,
        "question_text": w.question_text,
        "options": w.options or [],
        "selected_answer": w.selected_answer,
        "correct_answer": w.correct_answer,
        "explanation": w.explanation,
        "source_label": w.source_label or "",
        "key_summary": w.key_summary or "",
        "review_count": w.review_count,
        "is_resolved": w.is_resolved,
        "is_important": bool(w.is_important),
        "created_at": w.created_at.isoformat(),
    }


@router.post("/wrong-answers")
async def save_wrong_answer(req: WrongAnswerCreate):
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
    subject: str = Query(None),
    is_resolved: bool = Query(False),
):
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

    svc = LLMService()
    llm = svc.get_llm(x_session_token)
    prompt = NOTES_DETAIL_PROMPT.format(**note_data)
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    return {
        "note_id": note_id,
        "detail_markdown": response.content,
        **note_data,
    }


@router.patch("/wrong-answers/{note_id}/important")
async def toggle_important(note_id: str):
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
