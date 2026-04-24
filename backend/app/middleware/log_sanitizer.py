"""
[학습] app/middleware/log_sanitizer.py — 로그 민감정보 마스킹 필터

Python logging 모듈의 Filter 클래스를 상속해
로그 메시지에서 API Key 등 민감한 정보를 자동으로 마스킹합니다.

동작 방식:
  1. setup_log_filter()를 호출해 루트 로거에 필터를 등록합니다.
  2. 이후 모든 logger.info(), logger.warning() 등의 호출에 필터가 적용됩니다.
  3. 메시지가 필터를 통과할 때 정규식으로 민감 정보를 *** 로 치환합니다.
"""

import logging
import re


class SanitizeFilter(logging.Filter):
    """
    [학습] logging.Filter 상속
    filter(record) 메서드를 재정의해 LogRecord(로그 항목)를 검사/수정합니다.

    _RULES = [(정규식 패턴, 치환 문자열), ...] 형태로 규칙을 정의합니다.
    re.compile()로 미리 컴파일해두면 반복 호출 시 성능이 향상됩니다.
    """
    _RULES = [
        # OpenAI API Key: sk- 로 시작하는 20자 이상의 문자열
        (re.compile(r"sk-[A-Za-z0-9\-_]{20,}"), "sk-***"),
        # Anthropic API Key: sk-ant- 로 시작하는 문자열
        (re.compile(r"sk-ant-[A-Za-z0-9\-_]{20,}"), "sk-ant-***"),
        # JSON 형태의 api_key 필드값
        (re.compile(r'"api_key"\s*:\s*"[^"]+"'), '"api_key":"***"'),
        # HTTP 헤더의 세션 토큰
        (re.compile(r"X-Session-Token:\s*[\w\-]+"), "X-Session-Token:***"),
    ]

    def filter(self, record):
        """
        [학습] filter() 반환값이 True이면 로그가 출력됩니다.
        여기서는 항상 True를 반환해 로그를 차단하지 않고 내용만 수정합니다.

        record.getMessage() = 최종 포맷팅된 메시지 문자열을 반환합니다.
        수정 후 record.msg에 다시 할당하고, record.args를 ()로 비워야
        이중 포맷팅 오류를 방지할 수 있습니다.
        """
        msg = record.getMessage()
        for pat, rep in self._RULES:
            msg = pat.sub(rep, msg)  # 정규식 치환
        record.msg, record.args = msg, ()  # args를 빈 튜플로 교체해 포맷 충돌 방지
        return True  # 로그 출력 허용


def setup_log_filter():
    """
    [학습] 루트 로거(root logger)에 필터를 추가합니다.
    루트 로거는 모든 하위 로거의 최상위이므로,
    여기에 등록하면 앱 전체의 로그에 필터가 적용됩니다.
    """
    logging.getLogger().addFilter(SanitizeFilter())
