"""Stdio MCP server for one operator-selected, in-memory transcript."""

import os
import re
from functools import cache, lru_cache
from pathlib import Path

from .formats import write_new
from .history import Message
from .transcript import Style, code_blocks, raw_code, render_markdown, select_blocks


def _write_artifact(directory: Path, identity: os.stat_result, filename: str, text: str):
    """Verify the startup directory and bind creation to its descriptor when supported."""
    if os.open not in os.supports_dir_fd:
        if not os.path.samestat(identity, directory.stat()):
            raise ValueError("Output directory changed")
        return write_new(directory / filename, text)
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        if not os.path.samestat(identity, os.fstat(fd)):
            raise ValueError("Output directory changed")
        write_new(Path(filename), text, dir_fd=fd)
    finally:
        os.close(fd)


def build_server(messages: list[Message], output_dir: Path | None, max_chars: int, *, ruff: bool):
    if max_chars < 1:
        raise ValueError("--max-chars must be positive")
    if output_dir is not None:
        output_dir = output_dir.resolve(strict=True)
        if not output_dir.is_dir():
            raise ValueError("--output-dir must be a directory")
    try:
        from mcp.server.fastmcp import FastMCP
        from mcp.types import CallToolResult, TextContent, ToolAnnotations
    except ImportError as exc:
        raise ValueError("Install chatcomp[mcp] to serve a transcript") from exc

    app = FastMCP("chatcomp-transcript", log_level="WARNING")
    read = ToolAnnotations(readOnlyHint=True, openWorldHint=False)

    @cache
    def blocks():
        # A partial fence must not prevent inspecting the transcript as Markdown.
        return code_blocks(messages)

    @cache
    def markdown(style: Style):
        return render_markdown(messages, style)

    def result(summary, **fields):
        # ChatComp passes the whole MCP envelope to the provider. Send each code page only once.
        return CallToolResult(content=[TextContent(type="text", text=summary)], structuredContent=fields)

    def page(key, text, offset, **fields):
        if not 0 <= offset <= len(text):
            raise ValueError("Character offset out of range")
        end = min(offset + max_chars, len(text))
        return result(
            f"{key} characters {offset} to {end} of {len(text)}",
            **{key: text[offset:end]},
            **fields,
            total_chars=len(text),
            next_offset=end if end < len(text) else None,
        )

    def selected(index, lang):
        if (index is None) == (lang is None):
            raise ValueError("Specify one block index or one language to concatenate")
        matches = select_blocks(blocks(), lang, index)
        code = raw_code(matches, concat=lang is not None)
        return matches[0].lang, code

    @app.tool(annotations=read)
    def list_code_blocks(lang: str | None = None, offset: int = 0) -> CallToolResult:
        """List indices, message numbers, roles, languages and sizes without code. Page by next_offset."""
        matches = select_blocks(blocks(), lang)
        if not 0 <= offset <= len(matches):
            raise ValueError("List offset out of range")
        items = [b.summary() for b in matches[offset : offset + 16]]
        end = offset + len(items)
        return result(
            f"{len(matches)} matching blocks",
            blocks=items,
            total=len(matches),
            next_offset=end if end < len(matches) else None,
        )

    @app.tool(annotations=read)
    def extract_code(index: int | None = None, lang: str | None = None, offset: int = 0) -> CallToolResult:
        """Read one block by index OR concatenate one language. Continue at next_offset if present."""
        language, code = selected(index, lang)
        return page("code", code, offset, lang=language[:64])

    @app.tool(annotations=read)
    def history_to_markdown(style: Style = "readable", offset: int = 0) -> CallToolResult:
        """Read a page of role headings and text, or use chatcomp style for exact message data."""
        return page("markdown", markdown(style), offset)

    if ruff:
        from .preprocess import prepare_python as prepare

        @lru_cache(maxsize=4)
        def checked(index):
            return prepare(*selected(index, None))

        @app.tool(annotations=read)
        def prepare_python(index: int, offset: int = 0) -> CallToolResult:
            """Format and lint one Python block locally. Return a code page and up to ten diagnostics."""
            candidate = checked(index)
            issues = candidate["diagnostics"]
            return page(
                "code",
                candidate["code"],
                offset,
                lang="python",
                status=candidate["status"],
                diagnostics=issues[:10],
                diagnostic_count=len(issues),
            )

    if output_dir is not None:
        identity = output_dir.stat()
        create = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)

        def save(filename, text):
            if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}", filename):
                raise ValueError("Choose a simple filename without a directory")
            try:
                _write_artifact(output_dir, identity, filename, text)
            except OSError as exc:
                raise ValueError("Cannot create file. Choose a new writable filename.") from exc
            return result("File created", filename=filename, bytes=len(text.encode("utf-8")))

        @app.tool(annotations=create)
        def save_code(filename: str, index: int | None = None, lang: str | None = None) -> CallToolResult:
            """Create a file from one index OR all blocks of one language. Saves full code without paging."""
            _, code = selected(index, lang)
            return save(filename, code + "\n")

        @app.tool(annotations=create)
        def save_markdown(filename: str, style: Style = "readable") -> CallToolResult:
            """Create a complete Markdown export in the configured directory. Existing files stay intact."""
            return save(filename, markdown(style))

    return app
