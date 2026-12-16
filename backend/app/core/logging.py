"""Structured logging with request IDs and secret redaction."""

from __future__ import annotations

import logging
import re
from contextvars import ContextVar

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

SECRET_PATTERNS = [
    re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE),
    re.compile(r"(X-API-KEY['\":=\s]+)[A-Za-z0-9._\-]+", re.IGNORECASE),
    re.compile(r"\b(AIza[0-9A-Za-z\-_]{20,})\b"),
    re.compile(r"\b(sk-[0-9A-Za-z\-_]{16,})\b"),
]


def redact_secrets(message: str) -> str:
    out = message
    for pat in SECRET_PATTERNS:
        out = pat.sub(lambda m: f"{m.group(1)[:6]}***REDACTED***" if m.lastindex else "***REDACTED***", out)
    return out


class SecretRedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get("-")
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg)
        if record.args:
            try:
                formatted = record.getMessage()
                record.msg = redact_secrets(formatted)
                record.args = None
            except Exception:
                pass
        return True


def configure_logging(level: int = logging.INFO) -> None:
    root = logging.getLogger()
    if not root.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s level=%(levelname)s req=%(request_id)s logger=%(name)s msg=%(message)s"
        )
        handler.setFormatter(formatter)
        handler.addFilter(SecretRedactingFilter())
        root.addHandler(handler)
    else:
        for h in root.handlers:
            h.addFilter(SecretRedactingFilter())
    root.setLevel(level)
