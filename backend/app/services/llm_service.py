from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from fastapi import HTTPException
from app.core.key_session import resolve_key
from app.config import settings
from app.core.langsmith_setup import is_enabled as langsmith_is_enabled


class LLMService:
    def get_llm(self, session_token: str, run_name: str = None, tags: list = None):
        session = resolve_key(session_token)
        if not session:
            raise HTTPException(401, "세션 만료. API Key를 다시 입력해주세요.")
        return self._build(
            session["api_key"],
            session["provider"],
            session["model"],
            run_name=run_name,
            tags=tags or [],
        )

    def _build(self, api_key: str, provider: str, model: str, run_name: str = None, tags: list = None):
        if provider == "openai":
            llm = ChatOpenAI(
                model=model,
                api_key=api_key,
                temperature=0.7,
                streaming=True,
            )
        elif provider == "anthropic":
            llm = ChatAnthropic(
                model=model,
                api_key=api_key,
                temperature=0.7,
                streaming=True,
            )
        else:
            raise HTTPException(400, f"지원하지 않는 provider: {provider}")

        if langsmith_is_enabled():
            config = {"tags": ["감리사합격", provider] + (tags or [])}
            if run_name:
                config["run_name"] = run_name
            llm = llm.with_config(config)

        return llm
