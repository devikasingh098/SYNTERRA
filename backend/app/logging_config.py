"""Structured logging configuration with identifier redaction."""

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict

_SENSITIVE_KEY_PATTERN = re.compile(
    r"(patient_id|original_id|ssn|mrn|birth_date|dob|first_name|last_name|address|phone|email|salt|secret|token|password)",
    re.IGNORECASE,
)


def redact_sensitive_fields(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Return a copy of payload with sensitive or identifying keys redacted."""
    sanitized: Dict[str, Any] = {}
    for key, value in payload.items():
        if _SENSITIVE_KEY_PATTERN.search(str(key)):
            sanitized[key] = "[REDACTED]"
        elif isinstance(value, dict):
            sanitized[key] = redact_sensitive_fields(value)
        else:
            sanitized[key] = value
    return sanitized


class StructuredJsonFormatter(logging.Formatter):
    """Formats log records as single-line structured JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        log_payload: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        extra_fields = getattr(record, "extra_fields", None)
        if isinstance(extra_fields, dict):
            log_payload.update(redact_sensitive_fields(extra_fields))

        if record.exc_info:
            log_payload["exception_type"] = record.exc_info[0].__name__ if record.exc_info[0] else "Exception"

        return json.dumps(log_payload, default=str)


def configure_logging(log_level: str = "INFO") -> None:
    """Configure root and application loggers for structured output."""
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredJsonFormatter())

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    for noisy_logger in ("uvicorn.access",):
        logging.getLogger(noisy_logger).setLevel(logging.WARNING)
