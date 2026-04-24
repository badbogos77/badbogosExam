import logging
import re


class SanitizeFilter(logging.Filter):
    _RULES = [
        (re.compile(r"sk-[A-Za-z0-9\-_]{20,}"), "sk-***"),
        (re.compile(r"sk-ant-[A-Za-z0-9\-_]{20,}"), "sk-ant-***"),
        (re.compile(r'"api_key"\s*:\s*"[^"]+"'), '"api_key":"***"'),
        (re.compile(r"X-Session-Token:\s*[\w\-]+"), "X-Session-Token:***"),
    ]

    def filter(self, record):
        msg = record.getMessage()
        for pat, rep in self._RULES:
            msg = pat.sub(rep, msg)
        record.msg, record.args = msg, ()
        return True


def setup_log_filter():
    logging.getLogger().addFilter(SanitizeFilter())
