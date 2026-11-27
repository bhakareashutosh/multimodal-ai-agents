"""Structured observability logging with automatic secret redaction."""

from __future__ import annotations

import logging
import re
import sys

# Patterns that must never appear in application or workshop logs
_SECRET_PATTERNS = [
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),
    re.compile(r"(?i)(gemini_api_key|google_api_key|api_key|authorization|bearer)\s*[:=]\s*['\"]?([^\s,'\"]{8,})"),
]


def redact_secrets(text: str) -> str:
    """Scrub API keys and bearer tokens from any log string."""
    if not text:
        return text
    scrubbed = _SECRET_PATTERNS[0].sub("AIza[REDACTED]", text)
    scrubbed = _SECRET_PATTERNS[1].sub(r"\1=[REDACTED]", scrubbed)
    return scrubbed


class SecretRedactingFilter(logging.Filter):
    """Logging filter that strips sensitive credentials from messages and args."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_secrets(arg) if isinstance(arg, str) else arg
                    for arg in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: (redact_secrets(v) if isinstance(v, str) else v)
                    for k, v in record.args.items()
                }
        return True


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger once with secret redaction and clean timestamps."""
    root = logging.getLogger()
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    root.setLevel(numeric_level)

    if any(getattr(h, "_workshop_configured", False) for h in root.handlers):
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(numeric_level)
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    handler.addFilter(SecretRedactingFilter())
    handler._workshop_configured = True  # type: ignore[attr-defined]
    root.addHandler(handler)
