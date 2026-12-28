"""
Structured logging configuration for ChurnIQ.

Provides consistent timestamp, level, module name, and message formatting across
pipeline scripts while redacting database credentials and connection URLs.
"""
from __future__ import annotations

import logging
import os
import re
import sys

from src.utils.config import (
    DEFAULT_LOG_LEVEL,
    ENV_LOG_LEVEL,
    ENV_POSTGRES_PASSWORD,
)

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_URL_SECRET_RE = re.compile(r"(postgresql(?:\+\w+)?://[^:\s/]+:)([^@\s]+)(@)")
_VALID_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


class SecretRedactingFilter(logging.Filter):
    """Redact credential values and URI passwords from emitted log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        password = os.getenv(ENV_POSTGRES_PASSWORD, "")
        if password and password in message:
            message = message.replace(password, "***REDACTED***")
        message = _URL_SECRET_RE.sub(r"\1***REDACTED***\3", message)
        record.msg = message
        record.args = ()
        return True


def _resolve_level(level: str | None) -> int:
    raw = (level or os.getenv(ENV_LOG_LEVEL) or DEFAULT_LOG_LEVEL).upper()
    if raw not in _VALID_LEVELS:
        raw = DEFAULT_LOG_LEVEL
    return getattr(logging, raw)


def get_logger(name: str, level: str | None = None) -> logging.Logger:
    """Return a configured logger without attaching duplicate stream handlers."""
    logger = logging.getLogger(name)
    resolved_level = _resolve_level(level)
    logger.setLevel(resolved_level)

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(resolved_level)
        handler.setFormatter(logging.Formatter(fmt=LOG_FORMAT, datefmt=DATE_FORMAT))
        handler.addFilter(SecretRedactingFilter())
        logger.addHandler(handler)
        logger.propagate = False
    else:
        for handler in logger.handlers:
            handler.setLevel(resolved_level)

    return logger
