"""chatcomp: manage chat-completions message history from Python and an interactive CLI.

Importing this package has no side effects (SPEC-02 FR-3): no logging handlers, no files,
no `.env`, no FastAPI, and no `openai` import.
"""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

from .errors import fail_open, fail_open_wrapper
from .formats import register_format
from .history import Content, Message, MessageFormat, MessageHistory
from .logging_setup import logger, setup_logging
from .manager import MessageHistoryManager

try:
    __version__ = version("chatcomp")
except PackageNotFoundError:  # running from a source checkout without installing
    __version__ = "0.0.0+unknown"

__all__ = [
    "Content",
    "Message",
    "MessageFormat",
    "register_format",
    "MessageHistory",
    "MessageHistoryManager",
    "__version__",
    "fail_open",
    "fail_open_wrapper",
    "logger",
    "setup_logging",
]
