"""Use the real stdio transport to check the local transcript tool boundary."""

import asyncio
import json
import sys
from contextlib import asynccontextmanager

import pytest

from chatcomp.formats import encode_markdown, load
from chatcomp.transcript_mcp import build_server

mcp = pytest.importorskip("mcp")
memory = pytest.importorskip("mcp.shared.memory")


@asynccontextmanager
async def server(source, *args):
    params = mcp.StdioServerParameters(
        command=sys.executable, args=["-m", "chatcomp", "transcript", "serve", str(source), *args]
    )
    async with (
        asyncio.timeout(20),
        mcp.stdio_client(params) as streams,
        mcp.ClientSession(*streams) as client,
    ):
        await client.initialize()
        yield client


def test_stdio_reads_one_snapshot_and_pages_selected_code_without_exposing_prompts(tmp_path, capfd):
    source = tmp_path / "local history.md"
    source.write_text(
        encode_markdown(
            [
                {"role": "user", "content": "SECRET\n```py\nsecret\n```"},
                {"role": "assistant", "content": "```py\nabξde\n```\n```sh\ntrue\n```\n```py\nf\n```"},
            ]
        )
    )

    async def check():
        async with server(source, "--role", "assistant", "--max-chars", "3") as client:
            source.unlink()
            tools = {t.name for t in (await client.list_tools()).tools}
            assert {"history_to_markdown", "list_code_blocks", "extract_code"} <= tools
            assert not {"save_code", "save_markdown", "prepare_python"} & tools
            info = await client.call_tool("list_code_blocks", {"lang": "py"})
            assert not info.isError
            assert [b["index"] for b in info.structuredContent["blocks"]] == [1, 3]
            assert "abξde" not in info.model_dump_json()
            start = await client.call_tool("extract_code", {"index": 1})
            assert start.structuredContent["code"] == "abξ"
            assert start.structuredContent["next_offset"] == 3
            assert start.model_dump_json().count("abξ") == 1
            end = await client.call_tool("extract_code", {"index": 1, "offset": 3})
            assert end.structuredContent["code"] == "de"
            assert end.structuredContent["next_offset"] is None
            combined = await client.call_tool("extract_code", {"lang": "py", "offset": 5})
            assert combined.structuredContent["code"] == "\n\nf"
            md = await client.call_tool("history_to_markdown", {"offset": 3})
            assert md.structuredContent["markdown"] == "Ass"
            for bad in ({}, {"index": 0}, {"index": 1, "offset": -1}, {"index": 1, "lang": "py"}):
                assert (await client.call_tool("extract_code", bad)).isError

    asyncio.run(check())


def test_saves_whole_files_only_in_authorized_directory_and_never_clobbers(tmp_path):
    source = tmp_path / "answer.md"
    source.write_text("```python\nsafe = 2\n```")
    out = tmp_path / "artifacts"
    out.mkdir()
    old = out / "existing.py"
    old.write_text("keep")
    (out / "link.py").symlink_to(source)

    async def check():
        app = build_server(load(source), out, 2, ruff=False)
        async with memory.create_connected_server_and_client_session(app) as client:
            for name in (
                "../escape.py",
                str(tmp_path / "escape.py"),
                ".env",
                "link.py",
                "existing.py",
                "a/b.py",
            ):
                result = await client.call_tool("save_code", {"filename": name, "index": 1})
                assert result.isError, name
            saved = await client.call_tool("save_code", {"filename": "new.py", "lang": "python"})
            assert not saved.isError
            assert "safe =" not in json.dumps(saved.structuredContent)
            assert (out / "new.py").read_text() == "safe = 2\n"
            assert not (await client.call_tool("save_markdown", {"filename": "copy.md"})).isError
            assert (out / "copy.md").read_text() == "## User\n\n```python\nsafe = 2\n```\n"
            outside = tmp_path / "other"
            outside.mkdir()
            out.rename(tmp_path / "moved")
            out.symlink_to(outside, target_is_directory=True)
            assert (await client.call_tool("save_code", {"filename": "new.py", "index": 1})).isError
            assert not (outside / "new.py").exists()

    asyncio.run(check())
    assert not (tmp_path / "escape.py").exists()
    assert source.read_text() == "```python\nsafe = 2\n```"
    assert (tmp_path / "moved" / "existing.py").read_text() == "keep"


def test_optional_ruff_reports_diagnostics_and_pages_formatted_code(tmp_path):
    source = tmp_path / "check.md"
    source.write_text("```python\nx=42\n```\n```python\nprint(missing)\n```\n```sh\necho ok\n```")

    async def check():
        app = build_server(load(source), None, 3, ruff=True)
        async with memory.create_connected_server_and_client_session(app) as client:
            clean = await client.call_tool("prepare_python", {"index": 1})
            assert clean.structuredContent["code"] == "x ="
            assert clean.structuredContent["status"] == "prepared"
            issue = await client.call_tool("prepare_python", {"index": 2})
            assert issue.structuredContent["status"] == "hold"
            assert issue.structuredContent["diagnostics"][0]["rule"] == "F821"
            assert (await client.call_tool("prepare_python", {"index": 3})).isError

    asyncio.run(check())


def test_list_pages_keep_stable_indices_and_reject_invalid_offsets():
    messages = [{"role": "assistant", "content": "```js\n1\n```\n" * 18}]

    async def check():
        app = build_server(messages, None, 32, ruff=False)
        async with memory.create_connected_server_and_client_session(app) as client:
            first = (await client.call_tool("list_code_blocks", {})).structuredContent
            assert first["total"] == 18
            assert 0 < first["next_offset"] < 18
            last = (
                await client.call_tool("list_code_blocks", {"offset": first["next_offset"]})
            ).structuredContent
            assert not last["next_offset"]
            assert [b["index"] for b in first["blocks"] + last["blocks"]] == list(range(1, 19))
            assert (await client.call_tool("list_code_blocks", {"offset": 19})).isError
            assert (await client.call_tool("extract_code", {"index": 1, "offset": 2})).isError
            assert (await client.call_tool("extract_code", {})).isError
            assert (
                (await client.call_tool("extract_code", {"lang": "js", "offset": 0}))
                .structuredContent["code"]
                .startswith("1\n\n1")
            )

    asyncio.run(check())


def test_unfinished_fence_can_be_inspected_as_markdown_but_cannot_be_saved_as_code(tmp_path):
    raw = "```py\nunfinished"

    async def check():
        app = build_server([{"role": "assistant", "content": raw}], tmp_path, 100, ruff=False)
        async with memory.create_connected_server_and_client_session(app) as client:
            text = (await client.call_tool("history_to_markdown", {})).structuredContent
            assert raw in text["markdown"]
            assert (await client.call_tool("save_code", {"index": 1, "filename": "partial.py"})).isError
            assert not (tmp_path / "partial.py").exists()

    asyncio.run(check())
