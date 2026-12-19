"""Structured JSON logging with secret/credential redaction."""

import json
import logging
import re
from datetime import UTC, datetime

REDACT_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)(bearer\s+)[a-z0-9\-_.~+/]+=*"), r"\1[REDACTED]"),
    (re.compile(r"(wd_live_[a-z0-9]+_)[a-z0-9\-_]+", re.IGNORECASE), r"\1[REDACTED]"),
    (
        re.compile(
            r'(?i)("?(?:password|secret|token|api_key|authorization)"?\s*[:=]\s*)"?[^",\s}]+"?'
        ),
        r"\1[REDACTED]",
    ),
)


def redact_sensitive_text(message: str) -> str:
    """Scrub bearer tokens, API keys, and credential patterns from log lines."""
    cleaned = message
    for pattern, replacement in REDACT_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


class SecretRedactingFilter(logging.Filter):
    """Logging filter scrubbing secrets from formatted messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_sensitive_text(record.msg)
        if record.args:
            record.msg = redact_sensitive_text(record.getMessage())
            record.args = None
        return True


class JSONLogFormatter(logging.Formatter):
    """Minimal structured JSON log formatter."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_sensitive_text(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = redact_sensitive_text(self.formatException(record.exc_info))
        return json.dumps(payload, separators=(",", ":"))


def configure_logging(level: str = "INFO") -> None:
    """Attach structured JSON formatter and secret redaction to root logger."""
    handler = logging.StreamHandler()
    handler.setFormatter(JSONLogFormatter())
    handler.addFilter(SecretRedactingFilter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
