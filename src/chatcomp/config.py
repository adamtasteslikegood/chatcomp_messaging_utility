"""Runtime settings, read from the environment when asked rather than at import.

M1 only moves the existing environment reads here, so that `.env` (loaded in `cli.main`)
is applied before any value is read. The full flag > env > prompt > default resolver is
SPEC-02 M2 (FR-21..FR-25).
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

__all__ = [
    "DEFAULT_BASE_URL",
    "DEFAULT_MAX_RESPONSE_TIME_MS",
    "DEFAULT_MODEL",
    "Settings",
    "load_settings",
]

DEFAULT_BASE_URL = "https://inference.hetzner.com/v1"
DEFAULT_MODEL = "zai-org/GLM-5.3-Flash"
DEFAULT_MAX_RESPONSE_TIME_MS = 360_000
API_KEY_ENV = "HETZNER_INFERENCE_TOKEN"
_FALSE_VALUES = {"0", "false", "no", "off"}


@dataclass(frozen=True)
class Settings:
    base_url: str = DEFAULT_BASE_URL
    model: str = DEFAULT_MODEL
    stream: bool = True
    max_response_time_ms: int = DEFAULT_MAX_RESPONSE_TIME_MS
    api_key: str | None = field(default=None, repr=False)  # keep the key out of logs


def load_settings(environ: Mapping[str, str] | None = None) -> Settings:
    """Build Settings from the environment (defaults to `os.environ`)."""
    env = os.environ if environ is None else environ
    return Settings(
        base_url=env.get("CHAT_COMPLETIONS_URL", DEFAULT_BASE_URL),
        model=env.get("MODEL", DEFAULT_MODEL),
        stream=env.get("STREAM", "true").strip().lower() not in _FALSE_VALUES,
        max_response_time_ms=int(env.get("MAX_RESPONSE_TIME", str(DEFAULT_MAX_RESPONSE_TIME_MS))),
        api_key=env.get(API_KEY_ENV) or None,
    )
