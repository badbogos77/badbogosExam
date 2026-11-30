"""
[학습] app/api/routes/study.py — 학습자료 관리 엔드포인트

과목/챕터 목록 제공과 LangGraph Study Organizer를 통한 학습자료 생성·관리를 담당합니다.

엔드포인트:
  GET  /api/study/subjects                    → 6개 과목 목록
  GET  /api/study/subjects/{id}/chapters      → 과목별 챕터 목록 (최대 30개)
  POST /api/study/organize                    → LangGraph로 학습자료 생성
  GET  /api/study/materials                   → 생성된 학습자료 목록
  GET  /api/study/materials/{id}              → 학습자료 상세 조회
  DELETE /api/study/materials/{id}            → 학습자료 삭제
  POST /api/study/bookmark/{id}              → 북마크 토글
  GET  /api/study/search                      → 학습자료 전문 검색

과목 구성:
  6개 과목 × 각 30개 챕터 = 정보처리감리사 시험 전체 범위를 커버합니다.
"""

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse
from app.services.langgraph_service import LangGraphService
from app.models.schemas import StudyOrganizeRequest
from app.models.database import SessionLocal, StudyMaterial
from app.core.subjects import SUBJECTS, CHAPTERS
import uuid
from datetime import datetime

router = APIRouter(prefix="/api/study", tags=["study"])

@router.get("/subjects")
async def get_subjects():
    """6개 과목 목록을 반환합니다. (id, name, icon, color 포함)"""
    return SUBJECTS


@router.get("/subjects/{subject_id}/chapters")
async def get_chapters(subject_id: str):
    """
    [학습] 과목별 챕터 목록을 반환합니다.

    enumerate(list) → (인덱스, 값) 튜플을 순차적으로 반환합니다.
    챕터 id는 문자열 인덱스(0, 1, 2, ...)입니다.
    CHAPTERS에 없는 subject_id이면 빈 리스트를 반환합니다.
    """
    return [{"id": str(i), "name": ch} for i, ch in enumerate(CHAPTERS.get(subject_id, []))]


@router.post("/organize")
async def organize_content(req: StudyOrganizeRequest):
    """
    [학습] LangGraph Study Organizer로 학습자료를 생성하고 DB에 저장합니다.

    처리 흐름:
      1. LangGraphService.organize_study_material() → 6단계 워크플로우 실행
      2. material_id 생성: "study_20240101_a3b4c5" 형식 (날짜 + UUID 6자)
      3. 결과를 StudyMaterial 테이블에 저장 (content를 JSON으로 직렬화)
      4. 클라이언트에 id + confidence + 전체 결과 반환

    content JSON 구조:
      {
        "summary": "400자 요약",
        "key_concepts": ["개념1", "개념2", ...],
        "examples": [{"question": ..., "answer": ...}],
        "organized_content": "마크다운 학습자료",
        "confidence": {"score": 0.92, ...},
        "evaluation": {"hallucination": ..., "overall": ...},
        "search_sources": [{"title": ..., "url": ...}],
        "pdf_sources": [{"year": ..., "label": ...}]
      }
    """
    svc = LangGraphService()
    result = await svc.organize_study_material(
        req.subject, req.chapter, req.past_exams
    )
    # [학습] 고유 ID 생성: 날짜 + UUID 앞 6자리 조합
    material_id = f"study_{datetime.now().strftime('%Y%m%d')}_{uuid.uuid4().hex[:6]}"
    confidence = result.get("confidence", {})
    db = SessionLocal()
    try:
        mat = StudyMaterial(
            id=material_id,
            subject=req.subject,
            chapter=req.chapter,
            content={
                "summary": result.get("summary", ""),
                "key_concepts": result.get("key_concepts", []),
                "examples": result.get("examples", []),
                "organized_content": result.get("organized_content", ""),
                "confidence": confidence,
                "evaluation": result.get("evaluation", {}),
                "search_sources": [
                    {"title": r.get("title", ""), "url": r.get("url", "")}
                    for r in result.get("search_results", [])[:5]  # 출처 최대 5개
                ],
                "pdf_sources": result.get("pdf_sources", []),
            },
        )
        db.add(mat)
        db.commit()
    finally:
        db.close()
    # [학습] **result로 언패킹해 result의 모든 키를 응답에 포함합니다
    return {"id": material_id, "confidence": confidence, **result}


@router.get("/materials")
async def get_materials(
    subject: str = Query(None),
    bookmarked: bool = Query(False),
):
    """
    [학습] 저장된 학습자료 목록을 반환합니다.

    Query(None) → 파라미터 없어도 됨 (선택적 필터)
    Query(False) → 기본값 False (북마크 안 된 것도 포함)

    (m.content or {}).get("summary") → content가 None인 경우를 처리합니다.
    .order_by(created_at.desc()) → 최신 순 정렬
    """
    db = SessionLocal()
    try:
        q = db.query(StudyMaterial)
        if subject:
            q = q.filter(StudyMaterial.subject == subject)
        if bookmarked:
            q = q.filter(StudyMaterial.bookmarked == True)
        return [
            {
                "id": m.id,
                "subject": m.subject,
                "chapter": m.chapter,
                "bookmarked": m.bookmarked,
                "created_at": m.created_at.isoformat(),
                "summary": (m.content or {}).get("summary", ""),
            }
            for m in q.order_by(StudyMaterial.created_at.desc()).all()
        ]
    finally:
        db.close()


@router.get("/materials/{material_id}")
async def get_material_detail(material_id: str):
    """특정 학습자료의 전체 내용(content JSON 포함)을 반환합니다."""
    db = SessionLocal()
    try:
        m = db.query(StudyMaterial).filter(StudyMaterial.id == material_id).first()
        if not m:
            from fastapi import HTTPException
            raise HTTPException(404, "학습자료를 찾을 수 없습니다.")
        return {
            "id": m.id,
            "subject": m.subject,
            "chapter": m.chapter,
            "content": m.content,       # 전체 JSON 그대로 반환
            "bookmarked": m.bookmarked,
            "created_at": m.created_at.isoformat(),
        }
    finally:
        db.close()


@router.delete("/materials/{material_id}")
async def delete_material(material_id: str):
    """
    저장된 학습자료를 삭제합니다. 되돌릴 수 없습니다.
    (이 자료를 'MD 저장'으로 내보낸 저장파일은 남습니다)
    """
    db = SessionLocal()
    try:
        m = db.query(StudyMaterial).filter(StudyMaterial.id == material_id).first()
        if not m:
            from fastapi import HTTPException
            raise HTTPException(404, "학습자료를 찾을 수 없습니다.")
        db.delete(m)
        db.commit()
        return {"message": "삭제됨", "id": material_id}
    finally:
        db.close()


@router.post("/bookmark/{material_id}")
async def toggle_bookmark(material_id: str):
    """
    [학습] 북마크를 토글합니다 (켜기 ↔ 끄기).

    not m.bookmarked → 현재 값의 반대로 설정
    DB에 반영 후 새로운 bookmarked 상태를 반환합니다.
    """
    db = SessionLocal()
    try:
        m = db.query(StudyMaterial).filter(StudyMaterial.id == material_id).first()
        if not m:
            from fastapi import HTTPException
            raise HTTPException(404, "학습자료를 찾을 수 없습니다.")
        m.bookmarked = not m.bookmarked
        db.commit()
        return {"bookmarked": m.bookmarked}
    finally:
        db.close()


@router.get("/search")
async def search_materials(q: str = Query(...), subject: str = Query(None)):
    """
    [학습] 학습자료 전문 검색 (인메모리 필터링)

    Query(...) → 필수 파라미터 (없으면 422 에러)
    q.lower() in str(m.content).lower() → 대소문자 무관 전문 검색

    주의: 모든 자료를 메모리에 로드해 Python 수준에서 필터링합니다.
    데이터가 많아지면 성능 이슈가 발생할 수 있습니다.
    (개선 방향: SQLite FTS5 전문 검색 또는 PostgreSQL ILIKE 사용)
    """
    db = SessionLocal()
    try:
        query = db.query(StudyMaterial)
        if subject:
            query = query.filter(StudyMaterial.subject == subject)
        results = [
            {"id": m.id, "subject": m.subject, "chapter": m.chapter,
             "summary": (m.content or {}).get("summary", "")}
            for m in query.all()
            if q.lower() in str(m.content).lower()  # content JSON 전체에서 검색
        ]
        return results
    finally:
        db.close()
