"""The shared `chatcomp` logger and its explicit setup.

Importing this module configures nothing (SPEC-02 FR-3). Call `setup_logging()` from an
entry point.
"""

from __future__ import annotations

import logging
import os
import sys

__all__ = ["DEFAULT_LOG_FILE", "logger", "setup_logging"]

LOGGER_NAME = "chatcomp"
DEFAULT_LOG_FILE = "message_history.log"
_LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
_DISABLED_VALUES = {"", "none", "false", "off", "0"}

# One logger for the whole package. Child loggers would have no handlers, and
# `fail_open` decides between logger and stderr by checking for handlers.
logger = logging.getLogger(LOGGER_NAME)
logger.propagate = False


def setup_logging() -> logging.Logger:
    """Attach stderr and (optionally) file handlers to the package logger.

    Reads LOG_LEVEL and LOG_FILE at call time. Idempotent: calling it again does not add
    duplicate handlers. LOG_FILE unset -> DEFAULT_LOG_FILE; "", none, false, off, 0 -> no file.
    """
    logger.setLevel(_resolve_log_level(os.environ.get("LOG_LEVEL", "INFO")))
    formatter = logging.Formatter(_LOG_FORMAT)

    if not any(type(h) is logging.StreamHandler for h in logger.handlers):
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    log_file = _resolve_log_file(os.environ.get("LOG_FILE"))
    if log_file and not any(isinstance(h, logging.FileHandler) for h in logger.handlers):
        try:
            log_parent = os.path.dirname(log_file)
            if log_parent:
                os.makedirs(log_parent, exist_ok=True)
            file_handler = logging.FileHandler(log_file, encoding="utf-8")
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        except OSError as log_err:
            print(f"Warning: could not attach log file '{log_file}': {log_err}", file=sys.stderr)
    return logger


def _resolve_log_level(level_name: str | None) -> int:
    if not level_name:
        return logging.INFO
    return getattr(logging, level_name.upper(), logging.INFO)


def _resolve_log_file(raw_log_file: str | None) -> str | None:
    if raw_log_file is None:
        return DEFAULT_LOG_FILE
    if raw_log_file.strip().lower() in _DISABLED_VALUES:
        return None
    return raw_log_file.strip()
