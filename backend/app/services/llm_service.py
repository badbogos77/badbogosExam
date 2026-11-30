"""
[학습] app/services/llm_service.py — LLM(대형 언어 모델) 인스턴스 생성 서비스

로컬 Ollama 서버를 사용하는 LangChain ChatOllama 객체를 생성합니다.
모델과 컨텍스트 크기 등은 .env 의 OLLAMA_* 값으로 설정합니다 (config.py 참조).

핵심 패턴:
  1. 설정값으로 ChatOllama 생성
  2. LangSmith가 활성화된 경우 with_config()로 트레이싱 설정 주입
"""

from langchain_ollama import ChatOllama
from app.config import settings
from app.core.langsmith_setup import is_enabled as langsmith_is_enabled


class LLMService:
    def get_llm(self, run_name: str = None, tags: list = None, temperature: float = 0.7, schema=None):
        """
        [학습] LLM 객체를 생성해 반환합니다.

        ChatOllama는 LangChain의 BaseChatModel을 상속하므로
        ainvoke, astream 같은 공통 인터페이스를 사용합니다.

        temperature: 창의성 vs 일관성 (평가·분석 0, 문제·예시 0.3, 글쓰기 0.7)
        schema: Pydantic 모델을 주면 그 JSON 스키마 형태로만 생성합니다 (structured_output.py)
        num_ctx: 호출마다 같은 값을 보내야 모델이 다시 적재되지 않습니다
        keep_alive: 마지막 호출 후 모델을 GPU 메모리에 유지하는 시간

        run_name: LangSmith 대시보드에서 이 LLM 호출을 식별하는 이름
        tags: LangSmith 필터링에 사용할 태그 목록
        """
        llm = ChatOllama(
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            num_ctx=settings.ollama_num_ctx,
            num_predict=settings.ollama_num_predict,
            temperature=temperature,
            format=schema.model_json_schema() if schema else None,
            keep_alive="10m",
            client_kwargs={"timeout": settings.ollama_timeout},
        )

        # [학습] LangSmith 트레이싱 설정 주입
        # with_config()는 원본 LLM을 수정하지 않고 새 인스턴스를 반환합니다
        if langsmith_is_enabled():
            config = {"tags": ["감리사합격", "ollama"] + (tags or [])}
            if run_name:
                config["run_name"] = run_name
            llm = llm.with_config(config)

        return llm
