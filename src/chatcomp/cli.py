"""Command-line entry point: `chatcomp` and `python -m chatcomp`.

M1 parses only `--version`. The full argparse surface is SPEC-02 M2 (FR-26, FR-27).
Heavy imports happen after argument parsing so `--version` and `--help` stay fast.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Sequence

from . import __version__

__all__ = ["build_parser", "main"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chatcomp",
        description="Interactive chat-completions client that manages message history.",
    )
    parser.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    build_parser().parse_args(argv)

    _load_dotenv()

    from .config import load_settings
    from .logging_setup import setup_logging
    from .repl import run

    setup_logging()
    try:
        asyncio.run(run(load_settings()))
    except KeyboardInterrupt:
        print("\nInterrupted. Exiting...")
    return 0


def _load_dotenv() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except Exception as env_err:  # noqa: BLE001
        print(f"Warning: failed to load .env: {env_err}", file=sys.stderr)
