from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
import os
import json
from datetime import datetime

router = APIRouter(prefix="/api/files", tags=["files"])

_base = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
SAVE_DIR = os.path.join(_base, "data", "saved_files")
os.makedirs(SAVE_DIR, exist_ok=True)


class SaveFileRequest(BaseModel):
    filename: str
    content: str
    file_type: str = "study"  # study | chat
    subject: str = ""


def _safe_filename(name: str) -> str:
    safe = "".join(c if (c.isalnum() or c in "._- ") else "_" for c in name)
    return safe.strip("._- ")[:80]


def _read_meta(filepath: str) -> dict:
    meta_path = filepath + ".meta.json"
    if os.path.exists(meta_path):
        with open(meta_path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def _write_meta(filepath: str, meta: dict):
    meta_path = filepath + ".meta.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False)


@router.post("/save")
async def save_file(req: SaveFileRequest):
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
        **meta,
    }


@router.patch("/important/{filename}")
async def toggle_important(filename: str):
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
