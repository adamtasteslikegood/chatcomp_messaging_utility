"""Fail-open helpers: report an error and keep the program running with a default value."""

from __future__ import annotations

import inspect
import sys
import traceback
from functools import wraps
from typing import Any

from .logging_setup import logger

__all__ = ["fail_open", "fail_open_wrapper"]


def fail_open(
    e: Exception,
    tb: Any = None,
    *,
    context: str = "",
    default: Any = None,
) -> Any:
    """Log an exception and traceback to the logger (or stderr) and return `default`."""
    try:
        if tb is None:
            formatted_tb = "".join(traceback.format_exception(type(e), e, e.__traceback__)).strip()
        elif isinstance(tb, str):
            formatted_tb = tb.strip()
        else:
            formatted_tb = "".join(traceback.format_exception(type(e), e, tb)).strip()

        prefix = f"[{context}] " if context else ""
        message = f"{prefix}Fail-open caught {type(e).__name__}: {e}"
        if formatted_tb and formatted_tb != "NoneType: None":
            message = f"{message}\n{formatted_tb}"

        if logger.handlers:
            logger.error(message)
        else:
            print(message, file=sys.stderr)
    except Exception as inner_err:  # noqa: BLE001
        print(f"fail_open internal logging error: {inner_err} (original: {e})", file=sys.stderr)
    return default


def fail_open_wrapper(
    target: Any = None,
    tb: Any = None,
    *,
    context: str = "",
    default: Any = None,
) -> Any:
    """Fail-open error handler usable directly (`fail_open_wrapper(exc, tb)`) and as a
    sync/async decorator (`@fail_open_wrapper` or `@fail_open_wrapper(default=...)`).
    """
    if isinstance(target, Exception):
        return fail_open(target, tb, context=context, default=default)

    def _decorate(func):
        func_context = context or getattr(func, "__qualname__", getattr(func, "__name__", "callable"))
        if inspect.iscoroutinefunction(func):

            @wraps(func)
            async def _async_wrapped(*args, **kwargs):
                try:
                    return await func(*args, **kwargs)
                except Exception as exc:  # noqa: BLE001
                    return fail_open(exc, traceback.format_exc(), context=func_context, default=default)

            return _async_wrapped

        @wraps(func)
        def _sync_wrapped(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001
                return fail_open(exc, traceback.format_exc(), context=func_context, default=default)

        return _sync_wrapped

    if callable(target):
        return _decorate(target)
    return _decorate
