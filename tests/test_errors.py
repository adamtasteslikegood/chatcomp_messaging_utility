"""fail_open / fail_open_wrapper: errors are reported and a default is returned."""

from __future__ import annotations

import asyncio

from chatcomp import fail_open, fail_open_wrapper


def test_fail_open_returns_default_and_reports(capsys, caplog):
    assert fail_open(ValueError("boom"), context="ctx", default=7) == 7
    # Goes to the logger when it has handlers, otherwise to stderr.
    reported = capsys.readouterr().err + caplog.text
    assert "[ctx] Fail-open caught ValueError: boom" in reported


def test_wrapper_called_directly_with_exception():
    assert fail_open_wrapper(RuntimeError("x"), default="d") == "d"


def test_wrapper_as_sync_decorator():
    @fail_open_wrapper(default=-1)
    def explode():
        raise KeyError("k")

    @fail_open_wrapper
    def fine():
        return 3

    assert explode() == -1
    assert fine() == 3


def test_wrapper_as_async_decorator():
    @fail_open_wrapper(default="fallback")
    async def explode():
        raise OSError("io")

    assert asyncio.run(explode()) == "fallback"
