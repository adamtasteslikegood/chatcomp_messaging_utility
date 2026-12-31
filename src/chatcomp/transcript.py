"""Offline transcript transformations shared by the CLI and local tools."""

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

from . import formats
from .history import Content, Message, display_text

Style = Literal["readable", "chatcomp"]


def parse_transcript(text: str, input_format: str = "auto") -> list[Message]:
    """Accept a history, a single response, a journal or a standalone Markdown answer."""
    if input_format == "plain":
        return [{"role": "user", "content": text}]
    if input_format == "auto" and not text.lstrip().startswith(("[", "{")):
        input_format = "markdown"
    if input_format == "markdown":
        return formats.validate(formats.decode_markdown(text, warn_plain=False))
    if input_format == "jsonl":
        return formats.decode_lines(text, strict=True)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        if input_format == "auto" and "\n" in text.strip():
            return formats.decode_lines(text, strict=True)
        raise
    if isinstance(data, dict):
        if "messages" in data:
            data = data["messages"]
        elif "replace_history" in data or "partial" in data or ("index" in data and "ts" in data):
            return formats.decode_lines(text, strict=True)
        else:
            # A single 'chatcomp -f json' response omits the assistant role.
            data = [{"role": "assistant", **data}]
    return formats.validate(data)


def render_markdown(messages: list[Message], style: Style = "readable") -> str:
    if style == "chatcomp":
        return formats.encode_markdown(messages)
    return "\n".join(f"## {msg['role'].capitalize()}\n\n{display_text(msg['content'])}\n" for msg in messages)


@dataclass(frozen=True)
class Block:
    index: int
    message: int
    role: str
    lang: str
    code: str

    def payload(self) -> dict[str, str]:
        return {"lang": self.lang, "code": self.code}

    def summary(self) -> dict:
        return {
            "index": self.index,
            "message": self.message,
            "role": self.role[:64],
            "lang": self.lang[:64],
            "chars": len(self.code),
        }


def _texts(content: Content) -> Iterator[str]:
    if isinstance(content, str):
        yield content
    else:
        for part in content:
            if part.get("type", "text") in ("text", "input_text", "output_text") and isinstance(
                part.get("text"), str
            ):
                yield part["text"]


_OPEN = re.compile(r"^( {0,3})(`{3,}|~{3,})(.*)$")


def _fences(text: str) -> Iterator[tuple[str, str]]:
    """A matching delimiter closes the current fence. Shorter runs belong to its body."""
    lines = enumerate(text.replace("\r\n", "\n").split("\n"), start=1)
    for number, line in lines:
        match = _OPEN.match(line)
        if not match:
            continue
        indent, fence, info = match.groups()
        if fence[0] == "`" and "`" in info:
            continue
        lang = info.split(maxsplit=1)[0].lower() if info.strip() else "text"
        body = []
        for _, line in lines:
            stripped = line.lstrip(" ")
            end = stripped.rstrip(" \t")
            if len(line) - len(stripped) <= 3 and end.startswith(fence) and not end.strip(fence[0]):
                yield lang, "\n".join(body)
                break
            spaces = len(line) - len(stripped)
            body.append(line[min(len(indent), spaces) :])
        else:
            raise ValueError(f"Unclosed code fence starting at line {number} of a message part")


def code_blocks(messages: list[Message]) -> list[Block]:
    blocks = []
    for number, msg in enumerate(messages, start=1):
        for text in _texts(msg["content"]):
            for lang, code in _fences(text):
                blocks.append(Block(len(blocks) + 1, number, msg["role"], lang, code))
    return blocks


def select_blocks(blocks: list[Block], lang: str | None = None, index: int | None = None) -> list[Block]:
    if index is not None and not 1 <= index <= len(blocks):
        raise ValueError("Block index out of range (starts at 1)")
    if index is not None:
        blocks = [blocks[index - 1]]
    if lang is not None:
        blocks = [block for block in blocks if block.lang == lang.lower()]
    return blocks


def raw_code(blocks: list[Block], *, concat: bool) -> str:
    if not blocks:
        raise ValueError("No matching code blocks")
    return "\n\n".join(b.code for b in blocks) if concat else blocks[0].code
