from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173"
    database_url: str = "sqlite:///./data/app.db"
    upload_dir: str = "./data/study_materials"
    max_file_size: int = 10485760
    default_openai_model: str = "gpt-4o"
    default_anthropic_model: str = "claude-sonnet-4-6"

    # LangSmith — LANGSMITH_* 또는 LANGCHAIN_* 둘 다 지원
    langchain_tracing_v2: bool = False
    langsmith_api_key: Optional[str] = Field(
        None,
        validation_alias=AliasChoices("LANGSMITH_API_KEY", "LANGCHAIN_API_KEY"),
    )
    langsmith_project: str = Field(
        "감리사합격",
        validation_alias=AliasChoices("LANGSMITH_PROJECT", "LANGCHAIN_PROJECT"),
    )
    langchain_endpoint: str = "https://api.smith.langchain.com"

    # Tavily
    tavily_api_key: Optional[str] = Field(None, alias="TAVILY_API_KEY")

    @property
    def langsmith_enabled(self) -> bool:
        return (
            self.langchain_tracing_v2
            and bool(self.langsmith_api_key)
            and not (self.langsmith_api_key or "").startswith("ls__여기에")
        )

    @property
    def tavily_enabled(self) -> bool:
        return bool(self.tavily_api_key)

    class Config:
        env_file = ".env"
        populate_by_name = True


settings = Settings()
