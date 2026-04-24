"""
[학습] app/utils/file_handler.py — 파일 업로드 처리 유틸리티

aiofiles 라이브러리를 사용해 비동기(async) 방식으로 파일을 저장합니다.
동기 파일 I/O를 사용하면 다른 요청이 대기하므로, FastAPI에서는 aiofiles 사용이 권장됩니다.

청크(chunk) 방식으로 읽어서 메모리를 절약합니다.
(64KB씩 읽으면서 크기를 누적해 MAX_FILE_SIZE 초과 시 즉시 중단)
"""

import os
import uuid
import aiofiles
from fastapi import UploadFile, HTTPException

# 환경변수로 설정 오버라이드 가능 (기본값은 하드코딩된 경로)
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./data/study_materials")
MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE", 10485760))  # 10MB = 10 * 1024 * 1024

# 허용된 MIME 타입 집합 (set을 사용해 O(1) 검색)
ALLOWED_TYPES = {"application/pdf", "text/plain", "application/json"}


async def save_upload(file: UploadFile) -> str:
    """
    [학습] 업로드된 파일을 서버에 저장하고 저장 경로를 반환합니다.

    UploadFile = FastAPI가 멀티파트 폼 데이터에서 추출한 파일 객체입니다.
    .content_type → 브라우저가 보낸 MIME 타입 (조작 가능하므로 신뢰도 낮음)
    .filename → 원본 파일명 (경로 탐색 공격 방지를 위해 uuid로 재생성)

    보안 포인트:
    - 원본 파일명을 그대로 쓰면 ../../../etc/passwd 같은 경로 탐색 공격이 가능합니다.
    - uuid4()로 랜덤 이름을 생성해 원본명을 사용하지 않습니다.
    - 확장자만 원본에서 추출합니다 (os.path.splitext).
    """
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(400, f"허용되지 않는 파일 형식: {file.content_type}")

    # 업로드 디렉터리 생성 (없으면 자동 생성)
    os.makedirs(UPLOAD_DIR, exist_ok=True)

    # 원본 파일명에서 확장자만 추출 (예: ".pdf", ".txt")
    ext = os.path.splitext(file.filename or "")[1]

    # UUID 기반 안전한 파일명 생성 (예: "550e8400-e29b-41d4-a716-446655440000.pdf")
    filename = f"{uuid.uuid4()}{ext}"
    path = os.path.join(UPLOAD_DIR, filename)

    size = 0
    # [학습] async with aiofiles.open() = 비동기 파일 쓰기
    # "wb" = 바이너리 쓰기 모드 (텍스트가 아닌 이진 데이터로 저장)
    async with aiofiles.open(path, "wb") as f:
        # [학습] 왈러스 연산자(:=) = 대입과 조건 검사를 동시에 처리
        # chunk := await file.read(65536) → 64KB씩 읽고, 빈 bytes이면 루프 종료
        while chunk := await file.read(65536):  # 64KB 청크
            size += len(chunk)
            if size > MAX_FILE_SIZE:
                # 크기 초과 시 이미 쓴 파일을 삭제하고 413 에러 반환
                await f.close()
                os.remove(path)
                raise HTTPException(413, "파일 크기가 너무 큽니다.")
            await f.write(chunk)

    return path
