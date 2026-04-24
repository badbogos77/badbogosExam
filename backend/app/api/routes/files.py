"""
[학습] app/api/routes/files.py — 저장 파일(MD) 관리 엔드포인트

학습 자료나 채팅 내용을 마크다운(.md) 파일로 서버에 저장하고 관리합니다.
각 파일에는 메타데이터(파일 유형, 과목, 생성일 등)를 .meta.json 파일로 함께 저장합니다.

파일 시스템 구조:
  data/saved_files/
    ├── study_audit_20240101.md           ← 본문 파일
    ├── study_audit_20240101.md.meta.json ← 메타데이터 파일
    └── chat_2024-01-01T12-00-00.md

보안 고려사항:
  _safe_filename()으로 경로 탐색 공격을 방지합니다.
  (예: "../../etc/passwd" → "_._._etc_passwd"로 변환)

엔드포인트:
  POST   /api/files/save          → 파일 저장
  GET    /api/files/list          → 파일 목록 조회
  GET    /api/files/content/{fn}  → 파일 내용 조회
  PATCH  /api/files/important/{fn} → 중요 표시 토글
  DELETE /api/files/delete/{fn}   → 파일 삭제
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
import os
import json
from datetime import datetime

router = APIRouter(prefix="/api/files", tags=["files"])

# 저장 디렉터리: 이 파일의 위치를 기준으로 절대경로 계산
# __file__ → .../app/api/routes/files.py
# 3단계 위 → 프로젝트 루트, 그 아래 data/saved_files/
_base = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
SAVE_DIR = os.path.join(_base, "data", "saved_files")
os.makedirs(SAVE_DIR, exist_ok=True)


class SaveFileRequest(BaseModel):
    """파일 저장 요청 스키마"""
    filename: str               # 사용자가 입력한 파일명 (확장자 없어도 됨)
    content: str                # 마크다운 내용
    file_type: str = "study"    # "study" 또는 "chat"
    subject: str = ""           # 관련 과목 (빈 문자열 가능)


def _safe_filename(name: str) -> str:
    """
    [학습] 파일명에서 위험한 문자를 제거합니다. (경로 탐색 공격 방지)

    허용: 영숫자, 점(.), 밑줄(_), 하이픈(-), 공백( )
    그 외: 밑줄(_)로 치환
    앞뒤 공백/특수문자 제거, 최대 80자로 제한

    예시:
      "../../etc/passwd" → "_._._etc_passwd"
      "study 2024/01/01" → "study 2024_01_01"
    """
    safe = "".join(c if (c.isalnum() or c in "._- ") else "_" for c in name)
    return safe.strip("._- ")[:80]


def _read_meta(filepath: str) -> dict:
    """
    [학습] 파일에 대응하는 .meta.json을 읽어 딕셔너리로 반환합니다.
    메타 파일이 없으면 빈 딕셔너리를 반환합니다.
    """
    meta_path = filepath + ".meta.json"
    if os.path.exists(meta_path):
        with open(meta_path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def _write_meta(filepath: str, meta: dict):
    """메타데이터를 .meta.json 파일로 저장합니다."""
    meta_path = filepath + ".meta.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False)


@router.post("/save")
async def save_file(req: SaveFileRequest):
    """
    [학습] 마크다운 파일을 서버에 저장합니다.

    1. 파일명 안전하게 변환
    2. .md 확장자 자동 추가 (없는 경우)
    3. 본문 파일 쓰기 (UTF-8 인코딩)
    4. 메타데이터 파일 쓰기
    """
    safe = _safe_filename(req.filename)
    if not safe:
        raise HTTPException(400, "파일명이 유효하지 않습니다.")
    if not safe.endswith(".md"):
        safe += ".md"

    filepath = os.path.join(SAVE_DIR, safe)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(req.content)

    _write_meta(filepath, {
        "filename": safe,
        "file_type": req.file_type,
        "subject": req.subject,
        "created_at": datetime.now().isoformat(),
        "size": len(req.content),
        "is_important": False,
    })

    return {"filename": safe, "message": "저장 완료"}


@router.get("/list")
async def list_files(file_type: str = None, subject: str = None):
    """
    [학습] 저장된 파일 목록을 반환합니다.

    os.listdir(SAVE_DIR) → 디렉터리 내 파일명 목록
    sorted(..., reverse=True) → 파일명 역순 정렬 (날짜 포함 파일명이면 최신 순)

    .meta.json 파일은 목록에서 제외 (endswith(".md")로 필터링)
    file_type/subject 필터가 있으면 메타데이터와 비교해 필터링합니다.
    """
    files = []
    for fname in sorted(os.listdir(SAVE_DIR), reverse=True):
        if not fname.endswith(".md"):
            continue
        filepath = os.path.join(SAVE_DIR, fname)
        meta = _read_meta(filepath)
        if file_type and meta.get("file_type") != file_type:
            continue
        if subject and meta.get("subject") != subject:
            continue
        files.append({
            "filename": fname,
            "file_type": meta.get("file_type", "study"),
            "subject": meta.get("subject", ""),
            "created_at": meta.get("created_at", ""),
            "size": meta.get("size", 0),
            "is_important": bool(meta.get("is_important", False)),
        })
    return files


@router.get("/content/{filename}")
async def get_file_content(filename: str):
    """
    [학습] 특정 파일의 내용을 반환합니다.

    파일명을 _safe_filename()으로 정제해 경로 탐색 공격을 방지합니다.
    파일 내용과 메타데이터를 함께 반환합니다.
    """
    safe = _safe_filename(filename)
    if not safe.endswith(".md"):
        safe += ".md"
    filepath = os.path.join(SAVE_DIR, safe)
    if not os.path.exists(filepath):
        raise HTTPException(404, "파일을 찾을 수 없습니다.")
    with open(filepath, encoding="utf-8") as f:
        content = f.read()
    meta = _read_meta(filepath)
    return {
        "filename": safe,
        "content": content,
        "is_important": bool(meta.get("is_important", False)),
        **meta,   # 메타데이터 전체를 응답에 포함
    }


@router.patch("/important/{filename}")
async def toggle_important(filename: str):
    """
    [학습] 파일의 중요 표시를 토글합니다.

    파일을 직접 수정하지 않고 메타데이터 파일만 업데이트합니다.
    not bool(meta.get("is_important", False)) → 현재 값의 반대로 설정
    """
    safe = _safe_filename(filename)
    if not safe.endswith(".md"):
        safe += ".md"
    filepath = os.path.join(SAVE_DIR, safe)
    if not os.path.exists(filepath):
        raise HTTPException(404, "파일을 찾을 수 없습니다.")
    meta = _read_meta(filepath)
    meta["is_important"] = not bool(meta.get("is_important", False))
    _write_meta(filepath, meta)
    return {"filename": safe, "is_important": meta["is_important"]}


@router.delete("/delete/{filename}")
async def delete_file(filename: str):
    """
    [학습] 파일과 메타데이터를 모두 삭제합니다.

    파일이 없어도 오류 없이 성공 반환합니다 (멱등성 보장).
    본문 파일(.md)과 메타데이터 파일(.md.meta.json)을 각각 삭제합니다.
    """
    safe = _safe_filename(filename)
    if not safe.endswith(".md"):
        safe += ".md"
    filepath = os.path.join(SAVE_DIR, safe)
    if os.path.exists(filepath):
        os.remove(filepath)
    meta_path = filepath + ".meta.json"
    if os.path.exists(meta_path):
        os.remove(meta_path)
    return {"message": "삭제 완료"}
