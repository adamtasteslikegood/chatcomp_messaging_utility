"""Exercise the installed provider and MCP SDKs against loopback fixtures only."""

import io
import json
import os
import shlex
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from chatcomp.cli import main
from chatcomp.formats import load


@pytest.fixture
def provider(tmp_path, monkeypatch):
    calls = []
    usage = {"prompt_tokens": 6, "completion_tokens": 3, "total_tokens": 9}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            calls.append(body)
            body["_path"] = self.path
            if body["model"] == "reject" or (body["model"] == "legacy" and "stream_options" in body):
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"error":{"message":"invalid options"}}')
                return
            self.send_response(200)
            stream = body["stream"]
            self.send_header("Content-Type", "text/event-stream" if stream else "application/json")
            self.end_headers()
            base = {"id": "local-chat", "created": 1, "model": "local", "object": "chat.completion"}
            if stream:
                base["object"] = "chat.completion.chunk"
                for part in ["hel", "lo", None]:
                    chunk = {**base, "choices": [{"index": 0, "delta": {"content": part}}] if part else []}
                    if not part and "stream_options" in body:
                        chunk["usage"] = usage
                    self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
                self.wfile.write(b"data: [DONE]\n\n")
            else:
                message = {"role": "assistant", "content": "hello"}
                if body["model"] == "review-ok":
                    message["content"] = '{"status":"approved","issues":[]}'
                if body["model"] == "review-conflict":
                    message["content"] = (
                        '{"status":"approved","issues":[{"severity":"major","description":"Wrong result"}]}'
                    )
                if body["model"] == "review-duplicate":
                    message["content"] = '{"status":"reject","status":"approved","issues":[]}'
                if body.get("tools") and body["messages"][-1]["role"] != "tool":
                    message["content"] = None
                    message["tool_calls"] = [
                        {
                            "id": "t1",
                            "type": "function",
                            "function": {"name": "double", "arguments": '{"x":4}'},
                        }
                    ]
                    if body["model"] == "read-block":
                        message["tool_calls"][0]["function"] = {
                            "name": "extract_code",
                            "arguments": '{"index":1}',
                        }
                data = {
                    **base,
                    "choices": [{"message": message, "index": 0, "finish_reason": "stop"}],
                    "usage": usage,
                }
                self.wfile.write(json.dumps(data).encode())

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "stdin", io.StringIO("question"))
    monkeypatch.setenv("CHATCOMP_API_KEY", "sk-local-fake-value")
    monkeypatch.setenv("CHATCOMP_MODEL", "local")
    monkeypatch.setenv("CHATCOMP_STREAM", "on")
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        monkeypatch.setenv("CHATCOMP_BASE_URL", f"http://127.0.0.1:{server.server_port}/v1")
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield calls
        finally:
            server.shutdown()
            thread.join()


@pytest.mark.parametrize("legacy", [True, False])
def test_completion_path_is_appended_once(provider, monkeypatch, legacy):
    endpoint = os.environ["CHATCOMP_BASE_URL"] + "/chat/completions/"
    if legacy:
        monkeypatch.delenv("CHATCOMP_BASE_URL")
        monkeypatch.setenv("CHAT_COMPLETIONS_URL", endpoint)
    args = [] if legacy else ["--base-url", endpoint]
    assert main([*args, "-p", "test", "--no-stream"]) == 0
    assert [call["_path"] for call in provider] == ["/v1/chat/completions"]


@pytest.mark.parametrize("source", ["--load", "--resume"])
@pytest.mark.parametrize("alias", ["same", "hardlink"])
def test_echo_cannot_append_to_input_history(provider, source, alias):
    history = Path("history.json")
    original = b'[{"role": "user", "content": "keep me"}]'
    history.write_bytes(original)
    echo = history.absolute()
    if alias == "hardlink":
        echo = Path("echo.md")
        echo.hardlink_to(history)
    assert main([source, str(history), "-E", str(echo), "-p", "next"]) == 2
    assert history.read_bytes() == original
    assert provider == []


def test_echo_cannot_append_to_resolved_session_journal(provider):
    directory = Path("sessions/20261201T000000Z_abc123")
    directory.mkdir(parents=True)
    journal = directory / "history.jsonl"
    original = b'{"role":"user","content":"keep me"}\n'
    journal.write_bytes(original)
    assert main(["-D", "sessions", "-r", directory.name, "-E", str(journal), "-p", "next"]) == 2
    assert journal.read_bytes() == original
    assert provider == []


def test_stream_and_resume(provider, capsys):
    assert main(["-f", "json", "-o", "first.md", "-E", "echo.md", "-vv"]) == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert data["content"] == "hello" and data["usage"]["source"] == "provider"
    assert data["metrics"]["ttft_ms"] >= 0 and "DEBUG" in captured.err
    assert load(Path("first.md")) == load(Path("echo.md"))
    assert provider[0]["messages"][-1]["content"] == "question"
    assert main(["-p", "second", "--no-stream", "-r", "--no-metrics", "-q"]) == 0
    result = capsys.readouterr()
    assert result.out == "hello\n" and "tokens" not in result.err
    assert len(provider[-1]["messages"]) == 4
    sessions = list(Path(".chatcomp/sessions").iterdir())
    assert len(sessions) == 2
    child = next(p for p in sessions if p.name != data["session_id"])
    meta = json.loads((child / "meta.json").read_text())
    assert meta["parent_session"] == data["session_id"]
    assert meta["turns"][0]["total_tokens"] == 9 and meta["turns"][0]["ttft_ms"] is None


def test_stream_retry_and_error(provider, capsys):
    assert main(["-p", "test", "-m", "legacy", "--message-format", "parts"]) == 0
    result = capsys.readouterr()
    assert "estimated" in result.err and result.out == "hello\n"
    assert len(provider) == 2 and "stream_options" not in provider[-1]
    assert provider[-1]["messages"][-1]["content"] == [{"type": "text", "text": "test"}]
    assert main(["-p", "nothing", "-m", "reject", "--no-stream"]) == 1
    result = capsys.readouterr()
    assert not result.out and "Request failed" in result.err


@pytest.mark.parametrize("transport", ["stdio", "http"])
def test_mcp_client(transport, provider, tmp_path, capfd):
    pytest.importorskip("mcp")
    if transport == "stdio":
        server = tmp_path / "tools.py"
        server.write_text("""from mcp.server.fastmcp import FastMCP
app = FastMCP("test")
@app.tool()
def double(x: int) -> int:
    return x * 2
app.run()
""")
        args = ["--mcp-stdio", shlex.join([sys.executable, str(server)])]
        assert main([*args, "--allow-tool", "double", "-p", "run"]) == 0
    else:
        import socket
        import time

        import uvicorn
        from mcp.server.fastmcp import FastMCP

        app = FastMCP("test", stateless_http=True)

        @app.tool()
        def double(x: int) -> int:
            return x * 2

        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            url = f"http://127.0.0.1:{sock.getsockname()[1]}/mcp"
            server = uvicorn.Server(
                uvicorn.Config(app.streamable_http_app(), log_level="error", access_log=False)
            )
            thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
            thread.start()
            try:
                for _ in range(100):
                    if server.started:
                        break
                    time.sleep(0.02)
                assert server.started
                assert main(["--mcp-http", url, "--allow-tool", "double", "-p", "run"]) == 0
            finally:
                server.should_exit = True
                thread.join(timeout=5)
    assert capfd.readouterr().out == "hello\n"
    assert len(provider) == 2
    call, tool = provider[-1]["messages"][-2:]
    assert call["tool_calls"][0]["id"] == tool["tool_call_id"] == "t1"
    assert "8" in tool["content"]


def test_endpoint(provider, monkeypatch):
    import asyncio

    from openai import AsyncOpenAI

    from chatcomp.client import complete

    url = os.environ["CHATCOMP_BASE_URL"] + "/search"

    async def run():
        async with AsyncOpenAI(api_key="placeholder", base_url=os.environ["CHATCOMP_BASE_URL"]) as client:
            return await complete(client, "hi", endpoint=url, stream=False)

    reply = asyncio.run(run())
    assert reply.text == "hello" and reply.metrics.endpoint == url
    assert provider[0]["_path"] == "/v1/search"


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        ("review-ok", "approved"),
        ("review-conflict", "hold"),
        ("review-duplicate", "hold"),
        ("local", "hold"),
        ("reject", "hold"),
    ],
)
def test_only_explicit_review_can_approve_one_prepared_candidate(
    provider, monkeypatch, capsys, model, expected
):
    Path("approved.md").write_text("Set x to one.")
    raw = json.dumps({"lang": "python", "code": "x=1", "history": "omit me"})
    monkeypatch.setattr(sys, "stdin", io.StringIO(raw))
    result = main(["transcript", "prepare", "--review", "approved.md", "-m", model])
    assert result == (0 if expected == "approved" else 1)
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == expected
    assert payload["code"] == "x = 1\n"
    assert len(provider) == 1
    request = provider[0]
    assert request["_path"] == "/v1/chat/completions" and not request["stream"]
    assert len(request["messages"]) == 2 and not request.get("tools")
    user = json.loads(request["messages"][1]["content"])
    assert user["spec"] == "Set x to one." and user["code"] == payload["code"]
    assert "omit me" not in json.dumps(request)
    if model == "review-conflict":
        assert payload["review"]["issues"][0]["severity"] == "major"


def test_chatcomp_can_use_its_own_transcript_server_without_resending_history(provider, capfd):
    pytest.importorskip("mcp")
    path = Path("two answers.md")
    path.write_text("```python\nx = 2\n```\n```sh\nhidden-block\n```")
    command = shlex.join([sys.executable, "-m", "chatcomp", "transcript", "serve", str(path)])
    assert (
        main(["--mcp-stdio", command, "--allow-tool", "extract_code", "-m", "read-block", "-p", "inspect"])
        == 0
    )
    assert capfd.readouterr().out == "hello\n"
    assert len(provider) == 2
    assert [t["function"]["name"] for t in provider[0]["tools"]] == ["extract_code"]
    tool = provider[1]["messages"][-1]
    assert tool["role"] == "tool" and json.loads(tool["content"])["structuredContent"]["code"] == "x = 2"
    assert "hidden-block" not in json.dumps(provider)
