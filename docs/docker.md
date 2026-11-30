# Docker로 실행하기

이 PC에서만 접속하는 구성입니다. **로그인 기능이 없으므로 외부에 공개하지 마세요.**

## 준비
- WSL에 Docker Engine 설치: `sudo apt install -y docker.io docker-compose-v2 docker-buildx`
- Ollama 실행 중(`systemctl is-active ollama`), 모델 `gemma3:4b`
- `backend/.env` (`backend/.env.example` 을 복사해 작성)

## 실행 (저장소 루트에서)
```bash
docker compose up -d --build     # 빌드 후 실행
docker compose ps                # 상태 확인 (healthy)
docker compose logs -f           # 로그 보기
docker compose down              # 중지 (데이터는 남음)
```
브라우저에서 http://localhost:8000 을 엽니다.

## 알아두기
- 데이터는 `backend/data/` 에 저장되며 컨테이너를 다시 만들어도 남습니다.
- 코드를 바꾸면 `docker compose up -d --build` 를 다시 실행합니다.
- 모델을 바꾸려면 `backend/.env` 의 `OLLAMA_MODEL` 을 고치고 `docker compose up -d` 를 실행합니다.
- WSL이 켜져 있을 때만 동작합니다.
- AI가 만든 학습자료와 문제는 **틀릴 수 있으며 검수하지 않았습니다.**
