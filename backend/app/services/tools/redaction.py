"""Diagnostic Tool Output Redaction and Sensitive Data Masking."""

import re

# Comprehensive list of regex filters scrubbing secrets, keys, and tokens
REDACTION_RULES = [
    # Bearer tokens
    (re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), r"\1[REDACTED]"),
    # JWT tokens in general
    (
        re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
        "[REDACTED]",
    ),
    # Hindsight keys
    (re.compile(r"hs_(?:live|test)_[A-Za-z0-9_\-]+", re.IGNORECASE), "[REDACTED]"),
    # Google API / Gemini keys
    (re.compile(r"AIza[0-9A-Za-z\-_]{20,}", re.IGNORECASE), "[REDACTED]"),
    # Database connection strings with embedded passwords
    (
        re.compile(r"(postgres(?:ql)?://[^:]+:)([^@]+)(@)", re.IGNORECASE),
        r"\1[REDACTED]\3",
    ),
    # AWS Access Key IDs
    (re.compile(r"AKIA[0-9A-Z]{16}"), "[REDACTED]"),
    # PEM Private keys
    (
        re.compile(
            r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"
        ),
        "[REDACTED_PRIVATE_KEY]",
    ),
    # Common password and key assignments
    (
        re.compile(
            r"((?:password|passwd|pwd|jwt_secret|signing_key|api_key|secret_key)\s*[:=]\s*['\"]?)[^\s'\",;&]+(['\"]?)",
            re.IGNORECASE,
        ),
        r"\1[REDACTED]\2",
    ),
]


def redact_tool_output(raw_output: str) -> str:
    """Scrub all known sensitive credential and key patterns from raw tool outputs."""
    if not raw_output:
        return raw_output

    redacted = raw_output
    for pattern, replacement in REDACTION_RULES:
        redacted = pattern.sub(replacement, redacted)

    return redacted

