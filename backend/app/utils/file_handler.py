import os
import uuid
import aiofiles
from fastapi import UploadFile, HTTPException

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./data/study_materials")
MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE", 10485760))
ALLOWED_TYPES = {"application/pdf", "text/plain", "application/json"}


async def save_upload(file: UploadFile) -> str:
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(400, f"허용되지 않는 파일 형식: {file.content_type}")

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    ext = os.path.splitext(file.filename or "")[1]
    filename = f"{uuid.uuid4()}{ext}"
    path = os.path.join(UPLOAD_DIR, filename)

    size = 0
    async with aiofiles.open(path, "wb") as f:
        while chunk := await file.read(65536):
            size += len(chunk)
            if size > MAX_FILE_SIZE:
                await f.close()
                os.remove(path)
                raise HTTPException(413, "파일 크기가 너무 큽니다.")
            await f.write(chunk)

    return path
