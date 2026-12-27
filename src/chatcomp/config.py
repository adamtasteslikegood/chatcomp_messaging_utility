"""Resolve settings without mutating the environment or opening a terminal on import."""

import os
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from pathlib import Path
from urllib.parse import urlsplit

from .history import MessageFormat, MessageHistory

DEFAULT_BASE_URL = "https://inference.hetzner.com/v1"
DEFAULT_MODEL = "zai-org/GLM-5.3-Flash"
DEFAULT_MAX_RESPONSE_TIME_MS = 360_000
API_KEY_ENV = "CHATCOMP_API_KEY"
REDACTED = "[redacted]"
LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


def project_root():
    cwd = Path.cwd()
    for path in (cwd, *cwd.parents):
        if path == Path.home():
            break
        if (path / ".git").exists() or (path / "pyproject.toml").is_file():
            return path
    return cwd


def boolean(value):
    value = str(value).strip().lower()
    if value in {"1", "true", "on", "yes"}:
        return True
    if value in {"0", "false", "off", "no"}:
        return False
    raise ValueError("Expected true/false or on/off")


@dataclass
class Settings:
    base_url: str = DEFAULT_BASE_URL
    model: str = DEFAULT_MODEL
    stream: bool = True
    max_response_time_ms: int = DEFAULT_MAX_RESPONSE_TIME_MS
    api_key: str | None = field(default=None, repr=False)
    api_key_env: str = API_KEY_ENV
    system: str = MessageHistory.DEFAULT_SYSTEM_PROMPT
    log_level: str = "INFO"
    metrics: bool = True
    session_dir: str = ".chatcomp/sessions"
    message_format: MessageFormat = "auto"
    theme: str = "auto"
    color: str = "auto"
    source: dict[str, str] = field(default_factory=dict)

    def redact(self, text: str) -> str:
        if not self.api_key:
            return text
        if len(self.api_key) < 8:
            # Short local placeholders like "x" occur in unrelated words.
            return re.sub(r"(?<![\w-])" + re.escape(self.api_key) + r"(?![\w-])", REDACTED, text)
        return text.replace(self.api_key, REDACTED)

    def sanitize(self, value):
        """Redact values before serializing so secrets cannot corrupt JSON field names."""
        if isinstance(value, list):
            return [self.sanitize(item) for item in value]
        if isinstance(value, dict):
            return {k: self.sanitize(v) for k, v in value.items()}
        return self.redact(value) if isinstance(value, str) else value

    def public(self):
        data = {f.name: self.sanitize(getattr(self, f.name)) for f in fields(self) if f.name != "api_key"}
        data["api_key"] = REDACTED if self.api_key else None
        return data


def load_settings(environ: Mapping[str, str] | None = None, *, flags=None, dotenv=None, interactive=False):
    env = os.environ if environ is None else environ
    layers = [("flag", flags or {}), ("env", env), ("dotenv", dotenv or {})]
    result = Settings()

    def resolve(name, default, key=None, legacy=None):
        standard = "CHATCOMP_TIMEOUT_MS" if name == "max_response_time_ms" else "CHATCOMP_" + name.upper()
        if legacy and any(layer.get(legacy) for _, layer in layers[1:]):
            print(f"Warning: {legacy} is deprecated. Use {standard}.", file=sys.stderr)
        for source, layer in layers:
            candidate = name if source == "flag" else key or standard
            value = layer.get(candidate)
            if value is not None:
                result.source[name] = source
                return value
            if legacy and layer.get(legacy):
                result.source[name] = source
                return layer[legacy]
        result.source[name] = "default"
        return default

    result.model = resolve("model", DEFAULT_MODEL, legacy="MODEL")
    result.base_url = resolve("base_url", DEFAULT_BASE_URL, legacy="CHAT_COMPLETIONS_URL").rstrip("/")
    url = urlsplit(result.base_url)
    if (
        url.scheme not in ("http", "https")
        or not url.hostname
        or url.username is not None
        or url.query
        or url.fragment
    ):
        raise ValueError("Use an HTTP(S) base URL without credentials, query or fragment")
    # Older CHAT_COMPLETIONS_URL values may already contain the SDK's route.
    if url.path.endswith("/chat/completions"):
        result.base_url = result.base_url.removesuffix("/chat/completions")
    if not result.model.strip():
        raise ValueError("Model cannot be empty")
    result.api_key_env = resolve("api_key_env", API_KEY_ENV)
    if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", result.api_key_env):
        raise ValueError("Expected a valid API key variable name")
    legacy = "HETZNER_INFERENCE_TOKEN" if result.source["api_key_env"] == "default" else None
    result.api_key = resolve("api_key", None, result.api_key_env, legacy) or None
    result.stream = boolean(resolve("stream", True, legacy="STREAM"))
    result.metrics = boolean(resolve("metrics", True))
    result.max_response_time_ms = int(
        resolve("max_response_time_ms", DEFAULT_MAX_RESPONSE_TIME_MS, legacy="MAX_RESPONSE_TIME")
    )
    if result.max_response_time_ms <= 0:
        raise ValueError("Timeout must be positive")
    result.session_dir = resolve("session_dir", str(project_root() / ".chatcomp/sessions"))
    if not result.session_dir.strip():
        raise ValueError("Session directory cannot be empty")
    level = resolve("log_level", "INFO", legacy="LOG_LEVEL").upper()
    if level not in LEVELS:
        raise ValueError("Invalid log level")
    args = flags or {}
    shift = (args.get("quiet") or 0) - (args.get("verbose") or 0)
    result.log_level = LEVELS[max(0, min(len(LEVELS) - 1, LEVELS.index(level) + shift))]
    if shift:
        result.source["log_level"] = "flag"
    for name, choices in (
        ("theme", ("auto", "plain", "powerline", "nerd")),
        ("color", ("auto", "always", "never")),
        ("message_format", ("auto", "parts", "text")),
    ):
        value = resolve(name, "auto")
        if value not in choices:
            raise ValueError(f"{name} must be one of {', '.join(choices)}")
        setattr(result, name, value)
    _resolve_system(result, layers, interactive)
    return result


def _resolve_system(result, layers, interactive):
    result.source["system"] = "default"
    for source, layer in layers:
        key = "system" if source == "flag" else "CHATCOMP_SYSTEM_PROMPT"
        file_key = "system_file" if source == "flag" else key + "_FILE"
        system = layer.get(key)
        if system is None and layer.get(file_key):
            try:
                system = Path(layer[file_key]).expanduser().read_text(encoding="utf-8")
                if not system.strip():
                    raise ValueError("Empty system prompt file")
            except (OSError, ValueError) as error:
                if not interactive:
                    raise
                print(f"Warning: {error}", file=sys.stderr)
                continue
        if system is not None:
            result.system = system
            result.source["system"] = source
            break
