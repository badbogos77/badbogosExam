"""
[학습] app/services/structured_output.py — 스키마에 맞는 응답을 받는 공통 함수

format 으로 형태를 강제해도 다음 경우는 실패할 수 있어 여기서 한 번에 처리합니다.
  - 출력이 num_predict 에 걸려 잘림 (done_reason == "length")
  - 모델이 같은 토큰을 반복해 Ollama가 생성을 중단
  - 스키마가 강제하지 못하는 조건(숫자 범위 등) 위반
"""

import json

import httpx
from langchain_core.messages import HumanMessage
from ollama import ResponseError
from pydantic import ValidationError


class LLMOutputError(Exception):
    """LLM 응답이 정해진 형식에 맞지 않거나 생성이 중단된 경우. 메시지는 사용자에게 보여줍니다."""


# main.py 가 예외 처리기를 등록하는 AI 호출 오류 유형
LLM_ERRORS = (LLMOutputError, ConnectionError, httpx.ConnectError, httpx.TimeoutException)


def describe_llm_error(exc: Exception):
    """AI 호출 오류를 (HTTP 상태, 사용자 메시지)로 바꿉니다. 내부 오류 문구는 노출하지 않습니다."""
    if isinstance(exc, LLMOutputError):
        return 502, f"{exc} 다시 시도해주세요."
    if isinstance(exc, (ConnectionError, httpx.ConnectError)):
        return 503, "AI 서버(Ollama)에 연결할 수 없습니다. 서버 상태를 확인해주세요."
    if isinstance(exc, httpx.TimeoutException):
        return 504, "AI 응답 시간이 초과됐습니다. 잠시 후 다시 시도해주세요."
    return 500, "AI 처리 중 오류가 발생했습니다."


async def invoke_structured(llm, schema, prompt: str):
    """
    [학습] llm(format 이 설정된 객체)을 호출해 schema 인스턴스를 반환합니다.
    Ollama 문서의 권장에 따라 스키마를 프롬프트에도 포함합니다.
    """
    guide = "\n\n응답은 아래 JSON 스키마를 따르는 JSON만 출력하세요.\n" + json.dumps(
        schema.model_json_schema(), ensure_ascii=False
    )
    try:
        response = await llm.ainvoke([HumanMessage(content=prompt + guide)])
    except ResponseError as e:
        if "token repeat" not in str(e):
            raise
        raise LLMOutputError("AI가 같은 내용을 반복해 생성이 중단됐습니다.") from e

    if response.response_metadata.get("done_reason") == "length":
        raise LLMOutputError("AI 응답이 길이 제한에 걸려 잘렸습니다.")
    try:
        return schema.model_validate_json(response.content)
    except ValidationError as e:
        raise LLMOutputError(f"AI 응답이 정해진 형식과 다릅니다 ({e.error_count()}건).") from e
