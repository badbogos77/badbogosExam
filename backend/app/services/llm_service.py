"""
[학습] app/services/llm_service.py — LLM(대형 언어 모델) 인스턴스 생성 서비스

OpenAI(ChatOpenAI) 또는 Anthropic(ChatAnthropic) 중 사용자가 선택한
provider에 맞는 LangChain LLM 객체를 생성합니다.

핵심 패턴:
  1. 세션 토큰 → API Key 해석 (key_session)
  2. provider에 따라 LLM 클래스 선택 (ChatOpenAI / ChatAnthropic)
  3. LangSmith가 활성화된 경우 with_config()로 트레이싱 설정 주입
"""

from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from fastapi import HTTPException
from app.core.key_session import resolve_key
from app.config import settings
from app.core.langsmith_setup import is_enabled as langsmith_is_enabled


class LLMService:
    def get_llm(self, session_token: str, run_name: str = None, tags: list = None):
        """
        [학습] 세션 토큰으로 API Key를 조회하고 LLM 객체를 반환합니다.

        세션 토큰은 사용자가 API Key를 등록할 때 발급된 UUID입니다.
        resolve_key()가 None을 반환하면 세션이 만료된 것이므로 401을 반환합니다.

        run_name: LangSmith 대시보드에서 이 LLM 호출을 식별하는 이름
        tags: LangSmith 필터링에 사용할 태그 목록
        """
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
        """
        [학습] LLM 객체를 실제로 생성합니다.

        ChatOpenAI / ChatAnthropic 둘 다 LangChain의 BaseChatModel을 상속하므로
        동일한 인터페이스(ainvoke, astream 등)로 사용할 수 있습니다.

        temperature=0.7: 창의성 vs 일관성의 균형점
          - 0.0에 가까울수록 결정론적(항상 비슷한 답)
          - 1.0에 가까울수록 다양하고 창의적인 답 (하지만 일관성 감소)
        streaming=True: 토큰이 생성될 때마다 스트리밍으로 전송 가능

        LangSmith 트레이싱:
          - with_config()는 LangChain의 런타임 설정 오버라이드 메서드입니다.
          - run_name, tags를 지정하면 LangSmith 대시보드에서 각 LLM 호출을 추적합니다.
          - 활성화 여부를 langsmith_is_enabled()로 런타임에 확인합니다.
            (환경변수 대신 런타임 토글을 지원하기 위해 is_enabled()를 사용합니다)
        """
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

        # [학습] LangSmith 트레이싱 설정 주입
        # with_config()는 원본 LLM을 수정하지 않고 새 인스턴스를 반환합니다
        if langsmith_is_enabled():
            config = {"tags": ["감리사합격", provider] + (tags or [])}
            if run_name:
                config["run_name"] = run_name
            llm = llm.with_config(config)

        return llm
