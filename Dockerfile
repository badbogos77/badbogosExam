# 1) 화면 빌드
FROM node:24-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# 화면과 API를 같은 주소(FastAPI)에서 제공하므로 API 주소를 비워 둡니다
ENV VITE_API_BASE_URL=""
RUN npm run build

# 2) 실행
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 1000 --create-home app
COPY backend/app ./app
COPY --from=frontend /build/dist ./static
# 기출 PDF와 DB는 이미지에 넣지 않고 compose.yaml 에서 연결합니다
RUN mkdir data && chown app data
USER app
# 인증이 없으므로 이 PC에서만 접속할 수 있게 127.0.0.1 에 바인딩합니다
CMD ["uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"]
