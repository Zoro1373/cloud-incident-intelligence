"""Structured logging configuration with automated secret redaction filter.

Ensures Bearer tokens, Hindsight keys, Gemini/LLM keys, and credentials
are redacted before emitting logs.
"""

import logging
import re
import sys
from typing import Any, Union


class SecretRedactionFilter(logging.Filter):
    """Logging filter that scrubs sensitive credentials, keys, and tokens from log records."""

    # Regex patterns for sensitive tokens
    PATTERNS = [
        # Bearer tokens (JWT / API tokens)
        (re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), r"\1[REDACTED]"),
        # Hindsight live/test API keys
        (re.compile(r"hs_(?:live|test)_[A-Za-z0-9_\-]+", re.IGNORECASE), "[REDACTED]"),
        # Google Gemini / Cloud API keys (AIza...)
        (re.compile(r"AIza[0-9A-Za-z\-_]{20,}", re.IGNORECASE), "[REDACTED]"),
        # Key/Password assignments
        (
            re.compile(
                r"((?:password|passwd|pwd|jwt_secret|signing_key|api_key)\s*[:=]\s*['\"]?)[^\s'\",;&]+(['\"]?)",
                re.IGNORECASE,
            ),
            r"\1[REDACTED]\2",
        ),
        # Database connection strings with embedded passwords
        (
            re.compile(r"(postgres(?:ql)?://[^:]+:)([^@]+)(@)", re.IGNORECASE),
            r"\1[REDACTED]\3",
        ),
        # Raw JWT strings
        (
            re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
            "[REDACTED]",
        ),
    ]

    def redact_text(self, text: str) -> str:
        """Redact known secret patterns from a string."""
        if not text:
            return text
        result = text
        for pattern, replacement in self.PATTERNS:
            result = pattern.sub(replacement, result)
        return result

    def filter(self, record: Union[logging.LogRecord, str]) -> Union[bool, str]:
        """Filter and redact log records or direct strings."""
        if isinstance(record, str):
            # Support direct string redaction via filter(str)
            return self.redact_text(record)

        if isinstance(record.msg, str):
            record.msg = self.redact_text(record.msg)

        if record.args:
            if isinstance(record.args, dict):
                record.args = {
                    k: self.redact_text(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
            elif isinstance(record.args, tuple):
                record.args = tuple(
                    self.redact_text(v) if isinstance(v, str) else v for v in record.args
                )

        return True

    def __call__(self, record: Any) -> Any:
        return self.filter(record)


def setup_logging(level: str = "INFO") -> logging.Logger:
    """Set up structured logging with secret redaction filter."""
    logger = logging.getLogger("cloud_incident_intelligence")
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logger.setLevel(numeric_level)

    # Avoid duplicate handlers if re-initialized
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(numeric_level)
        formatter = logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] [%(name)s] [request_id=%(request_id)s]: %(message)s",
            defaults={"request_id": "-"},
        )
        handler.setFormatter(formatter)
        redaction_filter = SecretRedactionFilter()
        handler.addFilter(redaction_filter)
        logger.addHandler(handler)

    return logger
