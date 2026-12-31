"""Exercise the installed provider and MCP SDKs against loopback fixtures only."""

import io
import json
import os
import shlex
import subprocess
import sys
import threading
from contextlib import redirect_stderr
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from chatcomp.cli import main
from chatcomp.formats import load


@pytest.fixture
def review_choices():
    """Optional non-streaming responses for the approval tests."""
    return []


@pytest.fixture
def provider(tmp_path, monkeypatch, review_choices):
    calls = []
    usage = {"prompt_tokens": 6, "completion_tokens": 3, "total_tokens": 9}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            calls.append(body)
            body["_path"] = self.path
            if body["model"] in ("reject", "review-error") or (
                body["model"] == "legacy" and "stream_options" in body
            ):
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                detail = "invalid options"
                if body["model"] == "review-error":
                    detail = "fixture diagnostic: sk-local-fake-value sample-spec-marker"
                self.wfile.write(json.dumps({"error": {"message": detail}}).encode())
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
                    "choices": review_choices or [{"message": message, "index": 0, "finish_reason": "stop"}],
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
        server.write_text("""import sys
from mcp.server.fastmcp import FastMCP
print("local tool started", file=sys.stderr, flush=True)
app = FastMCP("test")
@app.tool()
def double(x: int) -> int:
    return x * 2
app.run()
""")
        args = ["--mcp-stdio", shlex.join([sys.executable, str(server)])]
        log = tmp_path / "tool.log"
        with log.open("w") as stream, redirect_stderr(stream):
            assert main([*args, "--allow-tool", "double", "-p", "run"]) == 0
        assert "local tool started" in log.read_text()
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


def _run_review_cli(model):
    """Run without logging or credentials inherited from the test runner."""
    Path("approved.md").write_text("sample-spec-marker")
    return subprocess.run(
        [sys.executable, "-m", "chatcomp", "transcript", "prepare", "--review", "approved.md", "-m", model],
        input=json.dumps({"lang": "python", "code": "x=1"}),
        env={
            "PATH": os.environ["PATH"],
            "HOME": str(Path.cwd()),
            "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src"),
            "CHATCOMP_BASE_URL": os.environ["CHATCOMP_BASE_URL"],
            "CHATCOMP_API_KEY": os.environ["CHATCOMP_API_KEY"],
        },
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def test_review_cli_reports_only_a_summary_on_provider_error(provider):
    result = _run_review_cli("review-error")
    assert len(provider) == 1
    assert result.returncode == 1 and json.loads(result.stdout)["status"] == "hold"
    assert "Request failed" in result.stderr
    for marker in ("sk-local-fake-value", "sample-spec-marker", "fixture diagnostic", "Traceback"):
        assert marker not in result.stderr + result.stdout
    assert len(result.stderr.splitlines()) == 1
    assert not Path(".chatcomp").exists()


def test_session_keeps_the_request_traceback_in_the_private_error_log(provider, capsys):
    assert main(["-m", "review-error", "-p", "sample-spec-marker", "--no-stream"]) == 1
    output = capsys.readouterr()
    [session] = Path(".chatcomp/sessions").iterdir()
    errors = (session / "errors.log").read_text()
    assert "Traceback (most recent call last)" in errors and "BadRequestError" in errors
    assert "sk-local-fake-value" not in errors
    for diagnostic in (output.err, (session / "session.log").read_text()):
        assert "Request failed" in diagnostic
        assert "Traceback" not in diagnostic and "sample-spec-marker" not in diagnostic
        assert "sk-local-fake-value" not in diagnostic and "fixture diagnostic" not in diagnostic


@pytest.mark.parametrize(
    ("finish", "extra", "expected"),
    [
        ("stop", {}, "approved"),
        ("length", {}, "hold"),
        ("content_filter", {}, "hold"),
        (None, {}, "hold"),
        ("stop", {"refusal": "declined"}, "hold"),
        ("stop", {"role": "user"}, "hold"),
        (
            "stop",
            {
                "tool_calls": [
                    {"id": "t", "type": "function", "function": {"name": "lookup", "arguments": "{}"}}
                ]
            },
            "hold",
        ),
        ("stop", {"function_call": {"name": "lookup", "arguments": "{}"}}, "hold"),
    ],
)
def test_review_cli_requires_complete_text(provider, review_choices, finish, extra, expected):
    msg = {"role": "assistant", "content": '{"status":"approved","issues":[]}', **extra}
    review_choices.append({"message": msg, "index": 0, "finish_reason": finish})
    result = _run_review_cli("review-response")
    assert len(provider) == 1
    assert result.returncode == (0 if expected == "approved" else 1)
    data = json.loads(result.stdout)
    assert data["status"] == data["review"]["status"] == expected
    assert not Path(".chatcomp").exists()


def test_review_does_not_choose_between_conflicting_answers(provider, review_choices):
    for index, status in enumerate(("approved", "reject")):
        message = {"role": "assistant", "content": json.dumps({"status": status, "issues": []})}
        review_choices.append({"index": index, "message": message, "finish_reason": "stop"})
    result = _run_review_cli("review-response")
    assert len(provider) == 1
    assert result.returncode == 1 and json.loads(result.stdout)["status"] == "hold"


@pytest.mark.parametrize(
    "content",
    [
        {"text": "unexpected object"},
        ["unexpected string"],
        '{"status":"approved","issues":[],"score":NaN}',
        '{"status":"approved","issues":[],"score":Infinity}',
        '{"status":"approved","issues":[],"score":1e9999}',
        r'{"status":"approved","issues":[],"note":"\ud800"}',
    ],
)
def test_review_cli_holds_malformed_content_and_returns_json(provider, review_choices, content):
    message = {"role": "assistant", "content": content}
    review_choices.append({"index": 0, "message": message, "finish_reason": "stop"})
    result = _run_review_cli("review-response")
    assert len(provider) == 1
    assert result.returncode == 1
    assert "Traceback" not in result.stderr
    assert json.loads(result.stdout)["status"] == "hold"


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
