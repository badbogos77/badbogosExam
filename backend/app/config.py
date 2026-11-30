"""
[학습] app/config.py — 앱 전체 환경변수 설정 관리

pydantic-settings 라이브러리를 사용해 .env 파일 → Python 객체로 자동 변환합니다.
Settings 클래스 인스턴스(settings)를 임포트해서 전역 설정값으로 사용합니다.
"""

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """
    [학습] BaseSettings 상속 = .env 파일의 값을 자동으로 읽어 속성에 할당합니다.
    예) .env 에 API_HOST=0.0.0.0 이 있으면 settings.api_host == "0.0.0.0"
    속성에 기본값이 있으면 .env 에 없어도 오류가 나지 않습니다.
    """

    # 서버 바인딩 주소 및 포트
    api_host: str = "0.0.0.0"   # 0.0.0.0 = 모든 네트워크 인터페이스에서 수신
    api_port: int = 8000

    # CORS 허용 출처 (쉼표로 복수 지정 가능: "http://a.com,http://b.com")
    cors_origins: str = "http://localhost:5173"

    # SQLAlchemy 데이터베이스 URL (sqlite:///경로 또는 postgresql://...)
    database_url: str = "sqlite:///./data/app.db"

    # 파일 업로드 저장 경로 및 최대 크기 (10MB = 10 * 1024 * 1024 bytes)
    upload_dir: str = "./data/study_materials"
    max_file_size: int = 10485760

    # ── 로컬 LLM (Ollama) ─────────────────────────────────────────────────
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "gemma3:4b"
    ollama_num_ctx: int = 8192       # 입력+출력 토큰 한도. 넘는 입력은 잘립니다
    ollama_num_predict: int = 4096   # 한 번에 생성하는 최대 토큰 수
    ollama_timeout: float = 600.0    # 응답이 이 시간(초) 동안 없으면 중단

    # 답변 품질 평가: 켜면 LLM 호출이 1회 늘고, 4B 모델의 점수는 신뢰도가 낮습니다
    chat_evaluation_enabled: bool = False
    study_evaluation_enabled: bool = False

    # ── LangSmith 트레이싱 설정 ──────────────────────────────────────────
    # LANGCHAIN_TRACING_V2=true 로 설정하면 모든 LLM 호출이 LangSmith에 기록됩니다
    langchain_tracing_v2: bool = False

    # [학습] AliasChoices = 여러 환경변수 이름 중 하나라도 있으면 읽어옴
    # LANGSMITH_API_KEY 또는 LANGCHAIN_API_KEY 둘 다 지원
    langsmith_api_key: Optional[str] = Field(
        None,
        validation_alias=AliasChoices("LANGSMITH_API_KEY", "LANGCHAIN_API_KEY"),
    )
    langsmith_project: str = Field(
        "감리사합격",
        validation_alias=AliasChoices("LANGSMITH_PROJECT", "LANGCHAIN_PROJECT"),
    )
    langchain_endpoint: str = "https://api.smith.langchain.com"

    # ── Tavily 웹 검색 API ────────────────────────────────────────────────
    # alias="TAVILY_API_KEY" → 환경변수 이름이 대문자여도 자동 매핑
    tavily_api_key: Optional[str] = Field(None, alias="TAVILY_API_KEY")
    # 무료(Researcher) 플랜의 월 1,000 크레딧에서 여유를 두고 멈춥니다 (basic 검색 1회 = 1 크레딧)
    tavily_monthly_limit: int = 950

    @property
    def langsmith_enabled(self) -> bool:
        """
        [학습] @property = 메서드를 속성처럼 호출 가능 (settings.langsmith_enabled)
        세 조건이 모두 참이어야 LangSmith 활성화:
          1) LANGCHAIN_TRACING_V2=true
          2) API 키가 실제로 존재
          3) 플레이스홀더 문자열이 아닐 것 (실수로 예시 값 그대로 쓰는 경우 방지)
        """
        return (
            self.langchain_tracing_v2
            and bool(self.langsmith_api_key)
            and not (self.langsmith_api_key or "").startswith("ls__여기에")
        )

    @property
    def tavily_enabled(self) -> bool:
        """Tavily API 키가 설정된 경우에만 웹 검색을 활성화합니다."""
        return bool(self.tavily_api_key)

    class Config:
        """
        [학습] pydantic-settings Config 클래스
        env_file = ".env" → 실행 디렉터리의 .env 파일을 자동으로 로드
        populate_by_name = True → alias 외에 원래 속성명으로도 설정값 할당 허용
        """
        env_file = ".env"
        populate_by_name = True


# [학습] 모듈 수준 싱글톤 — 이 객체를 다른 모듈에서 임포트해서 사용합니다
# from app.config import settings
settings = Settings()
