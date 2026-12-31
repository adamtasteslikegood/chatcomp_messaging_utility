"""Transcript codecs and private, atomic UTF-8 file operations."""

import json
import math
import os
import re
import tempfile
from collections.abc import Callable
from pathlib import Path

from .history import Message, normalize
from .logging_setup import logger

_CODECS: dict[str, tuple[Callable, Callable]] = {}


def register_format(ext: str, encoder: Callable, decoder: Callable) -> None:
    _CODECS["." + ext.lower().lstrip(".")] = encoder, decoder


def codec(path: Path) -> tuple[Callable, Callable]:
    ext = path.suffix.lower() or ".json"
    if ext not in _CODECS:
        raise ValueError(f"Unsupported format {ext}. Choose {', '.join(_CODECS)}")
    return _CODECS[ext]


def encode_json(messages):
    return json.dumps(messages, ensure_ascii=False, indent=2) + "\n"


def encode_lines(messages):
    return "".join(json.dumps(m, ensure_ascii=False) + "\n" for m in messages)


def _validate_partial(item: dict) -> None:
    """Skip only valid journal fragments during strict transcript extraction."""
    ts, index = item.get("ts"), item.get("index")
    valid_ts = type(ts) is int or (isinstance(ts, float) and math.isfinite(ts))
    if isinstance(ts, str):
        valid_ts = bool(ts.strip())
    if (
        not isinstance(item["partial"], bool)
        or "replace_history" in item
        or type(index) is not int
        or index < 0
        or not valid_ts
    ):
        raise ValueError("Invalid partial journal record")
    if item["partial"]:
        normalize(item)


def decode_lines(text, *, strict=False):
    messages = []
    for number, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
            if strict and isinstance(item, dict) and "partial" in item:
                _validate_partial(item)
            if isinstance(item, dict) and "role" not in item and "replace_history" in item:
                messages = validate(item["replace_history"])
            elif isinstance(item, dict) and "ts" in item and "index" in item:
                if not item.get("partial"):
                    messages.append(normalize({k: v for k, v in item.items() if k not in ("ts", "index")}))
            else:
                messages.append(normalize(item))
        except ValueError as error:
            if strict:
                raise ValueError(f"Invalid JSONL message on line {number}") from error
            logger.warning("Skipping invalid JSONL line %d", number)
    return messages


def encode_markdown(messages):
    """Choose a longer fence than any run in the body, preserving even final newlines."""
    blocks = []
    for msg in messages:
        role = msg["role"]
        if "\n" in role or "\r" in role:
            raise ValueError("Invalid Markdown role")
        body = msg["content"]
        info = "markdown"
        if not isinstance(body, str) or len(msg) > 2:
            info = "chatcomp-json"
            body = json.dumps({k: v for k, v in msg.items() if k != "role"}, indent=2, ensure_ascii=False)
        fence = "`" * (1 + max([2, *(len(run) for run in re.findall(r"`+", body))]))
        blocks.append(f"## {role}\n\n{fence}{info}\n{body}\n{fence}\n\n")
    return "".join(blocks) or "<!-- chatcomp empty -->\n"


# Match the block's line ending without normalizing newlines inside message bodies.
_HEADER = re.compile(r"## ([^\r\n]+)(\r?\n)\2(`{3,})(markdown|chatcomp-json)\2")


def decode_markdown(text, *, warn_plain=True):
    if text in ("<!-- chatcomp empty -->\n", "<!-- chatcomp empty -->\r\n"):
        return []
    if not _HEADER.match(text):
        if warn_plain:
            logger.warning("Reading plain Markdown as one user message")
        return [{"role": "user", "content": text}]
    messages = []
    pos = 0
    while pos < len(text):
        match = _HEADER.match(text, pos)
        if not match:
            raise ValueError("Expected a chatcomp role heading")
        role, newline, fence, info = match.groups()
        end = text.find(newline + fence, match.end())
        if end < 0:
            raise ValueError("Missing closing Markdown fence")
        body = text[match.end() : end]
        fields = json.loads(body) if info == "chatcomp-json" else {"content": body}
        if not isinstance(fields, dict):
            raise ValueError("Invalid message fields")
        messages.append({**fields, "role": role})
        pos = end + len(newline) + len(fence)
        while text.startswith(newline, pos):
            pos += len(newline)
    return messages


def validate(items):
    if not isinstance(items, list):
        raise ValueError("Expected an array of messages")
    return [normalize(m) for m in items]


def load(path: Path) -> list[Message]:
    _, decode = codec(path)
    return validate(decode(path.read_bytes().decode("utf-8")))


def write_new(path: Path, text: str, *, dir_fd: int | None = None) -> None:
    """Create a private artifact without replacing an existing path or following its symlink."""
    data = text.encode("utf-8")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=dir_fd)
    with os.fdopen(fd, "wb") as out:
        out.write(data)


def atomic_write(path: Path, text: str):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        try:
            temp.write(text.encode("utf-8"))
            temp.flush()
            os.fsync(temp.fileno())
            temp.close()
            os.replace(temp.name, path)
        finally:
            Path(temp.name).unlink(missing_ok=True)


def save(path: Path, messages: list[Message]):
    encode, _ = codec(path)
    atomic_write(path, encode(messages))


register_format("json", encode_json, json.loads)
register_format("jsonl", encode_lines, decode_lines)
for extension in ("md", "markdown"):
    register_format(extension, encode_markdown, decode_markdown)
