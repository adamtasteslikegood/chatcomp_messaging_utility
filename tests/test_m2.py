import asyncio
import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from chatcomp import MessageHistory, MessageHistoryManager, formats
from chatcomp.cli import main
from chatcomp.client import Reply
from chatcomp.config import Settings, load_settings
from chatcomp.logging_setup import close_logging, logger
from chatcomp.metrics import TurnMetrics
from chatcomp.repl import Chat, completion
from chatcomp.session import Session, resume_path
from chatcomp.terminal import Terminal
from chatcomp.tools import ToolSet


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for key in list(os.environ):
        if key.startswith(("CHATCOMP_", "HETZNER_")) or key in {
            "STREAM",
            "MODEL",
            "LOG_LEVEL",
            "MAX_RESPONSE_TIME",
            "CHAT_COMPLETIONS_URL",
        }:
            monkeypatch.delenv(key)
    yield
    close_logging()


def test_modes_and_validation():
    h = MessageHistory(message_format="parts")
    h(("user", "hello"))
    h(assistant="world")
    assert h[1]["content"] == [{"type": "text", "text": "hello"}]
    text = MessageHistory(message_format="text")
    text.history = h.history
    assert text[2]["content"] == "world"
    image = {"type": "image_url", "image_url": {"url": "data:image/png;base64,abcd"}}
    h.add_message("user", [image])
    with pytest.raises(ValueError, match="Non-text"):
        text.history = h.history
    assert len(text) == 3
    text[1] = h[1]
    assert text[1]["content"] == "hello"
    del text[text[1]]
    assert text.get_last_message() in text
    with pytest.raises(ValueError):
        text.add_message("user", 42)


@pytest.mark.parametrize("suffix", ["md", "markdown", "json", "jsonl"])
def test_exact_transcripts(suffix):
    m = MessageHistoryManager()
    for value in (
        "",
        "## user\n\n```markdown\n👋\r\n```\n\n",
        "a\u2028b\r\n",
        "```````",
        [{"type": "text", "text": "☺"}],
    ):
        m.add_message("user", value)
    m.add_message("assistant", "", tool_calls=[{"id": "abc"}])
    m.add_message("tool", "answer", tool_call_id="abc")
    path = Path("space here") / f"log.{suffix}"
    m.save_history_to_file(path)
    assert path.stat().st_mode & 0o777 == 0o600
    assert formats.load(path) == m.history
    assert formats.decode_markdown(formats.encode_markdown([])) == []


def test_markdown_crlf_framing_preserves_roles_and_body_bytes():
    messages = [
        {"role": "system", "content": "sample"},
        {"role": "user", "content": [{"type": "text", "text": "line\nnext"}]},
        {"role": "assistant", "content": "first\n## user\n```\n"},
    ]
    path = Path("windows.md")
    path.write_bytes(formats.encode_markdown(messages).replace("\n", "\r\n").encode())
    assert formats.load(path) == [
        *messages[:2],
        {"role": "assistant", "content": "first\r\n## user\r\n```\r\n"},
    ]
    assert formats.decode_markdown("<!-- chatcomp empty -->\r\n") == []


def test_bad_files_and_registry():
    assert formats.decode_markdown("# notes")[0]["content"] == "# notes"
    assert formats.decode_lines('bad\n{"role":"user","content":"yes"}')[0]["content"] == "yes"
    with pytest.raises(ValueError):
        formats.decode_markdown("## user\n\n```markdown\noops")
    with pytest.raises(ValueError):
        formats.validate({"role": "user"})
    with pytest.raises(ValueError):
        formats.codec(Path("f.xyz"))
    formats.register_format(".custom", formats.encode_json, json.loads)
    formats.save(Path("output.custom"), [])
    assert formats.load(Path("output.custom")) == []


def test_manager_output_and_delegation(capsys):
    m = MessageHistoryManager()
    m.set_system_message("test")
    m.set_filename("answer.md").set_output_file("out/")
    assert m.get_filename() == "answer.md" and m.get_file_extension() == ".md"
    m.add_message("user", [{"type": "text", "text": "only content"}])
    m.write_output(m.get_last_message())
    m.log_messages()
    assert Path(m.get_output_file()).read_text() == "only content"
    assert capsys.readouterr().out == ""
    assert m.get_system_message() == m.get_message_by_index(0) == m[0]
    assert m[1] in m and list(m) == m.get_history()
    assert m.remove_message_by_index(1)
    assert not m.clear_history().history


def test_flags_env_and_config(monkeypatch, capsys):
    Path(".env").write_text(
        "CHATCOMP_SYSTEM_PROMPT=local\nCHATCOMP_API_KEY=sk-test-123456789\nCHATCOMP_STREAM=0\n"
    )
    monkeypatch.setenv("CHATCOMP_SYSTEM_PROMPT", "export")
    monkeypatch.setenv("CHATCOMP_MODEL", "preferred")
    monkeypatch.setenv("MODEL", "old")
    for flags, expected in (([], "export"), (["-s", "flag"], "flag")):
        assert main(["--show-config", *flags]) == 0
        output = capsys.readouterr()
        data = json.loads(output.out)
        assert data["system"] == expected and data["model"] == "preferred"
        assert not data["stream"] and data["source"]["stream"] == "dotenv"
        assert data["api_key"] == "[redacted]"
        assert "6789" not in output.out + output.err
        assert output.err.count("deprecated") == 1
    Path("rules").write_text("file")
    s = load_settings(
        {"CHATCOMP_SYSTEM_PROMPT": "env", "ALT": "abc"},
        flags={"system_file": "rules", "api_key_env": "ALT", "verbose": 2},
    )
    assert s.api_key == "abc" and s.system == "file" and s.log_level == "DEBUG"
    assert main(["--show-config", "-S", "missing"]) == 2
    assert load_settings({}, flags={"system_file": "missing"}, interactive=True).source["system"] == "default"


def test_credential_sources_and_warnings(monkeypatch, capsys):
    assert load_settings({}).public()["api_key"] is None
    monkeypatch.setenv("HETZNER_INFERENCE_TOKEN", "legacy-fixture-tail")
    monkeypatch.setenv("MAX_RESPONSE_TIME", "1500")
    assert main(["--show-config"]) == 0
    output = capsys.readouterr()
    config = json.loads(output.out)
    assert config["api_key"] == "[redacted]"
    assert config["max_response_time_ms"] == 1500
    assert "tail" not in output.out + output.err
    assert output.err.count("HETZNER_INFERENCE_TOKEN is deprecated. Use CHATCOMP_API_KEY.") == 1
    assert output.err.count("MAX_RESPONSE_TIME is deprecated. Use CHATCOMP_TIMEOUT_MS.") == 1

    monkeypatch.setenv("ALT_TOKEN", "provider-fixture-tail")
    monkeypatch.setenv("CHATCOMP_SYSTEM_PROMPT", "Example provider-fixture-tail")
    assert main(["--api-key-env", "ALT_TOKEN", "--show-config"]) == 0
    output = capsys.readouterr()
    config = json.loads(output.out)
    assert config["api_key_env"] == "ALT_TOKEN"
    assert config["system"] == "Example [redacted]"
    assert "tail" not in output.out + output.err
    assert "HETZNER_INFERENCE_TOKEN" not in output.err


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("BASE_URL", "ftp://x"),
        ("BASE_URL", "https://:password@example.org/v1"),
        ("STREAM", "x"),
        ("TIMEOUT_MS", "0"),
        ("MODEL", ""),
        ("LOG_LEVEL", "bad"),
        ("COLOR", "x"),
    ],
)
def test_invalid_settings(key, value):
    with pytest.raises(ValueError):
        load_settings({"CHATCOMP_" + key: value})


def test_journal_replay_and_redaction(tmp_path):
    root = tmp_path / "sessions"
    secret = "test-credential-TAIL"  # noqa: S105 - fictitious test value
    session = Session(Settings(api_key=secret, session_dir=str(root)), echo_file="echo.md")
    h = MessageHistory()
    session.append(h[0])
    session.append({"role": "user", "content": "undo me"})
    session.append({"role": "user", "content": [{"type": "text", "text": secret}]})
    session.replace(h.history)
    session.append({"role": "assistant", "content": "partial"}, partial=True)
    try:
        raise RuntimeError(secret + "\nline 2")
    except RuntimeError:
        logger.exception("Example\ntraceback")
    session.finish(h.history)
    directory = session.directory
    assert directory.stat().st_mode & 0o777 == 0o700
    assert {p.name for p in directory.iterdir()} == {
        "history.jsonl",
        "meta.json",
        "messages.json",
        "session.log",
        "errors.log",
    }
    for file in directory.iterdir():
        assert file.stat().st_mode & 0o777 == 0o600
        assert "TAIL" not in file.read_text()
    assert "TAIL" not in Path("echo.md").read_text()
    assert "[redacted]" in Path("echo.md").read_text()
    diagnostic = (directory / "session.log").read_text()
    assert "undo me" not in diagnostic and "Traceback" not in diagnostic
    assert "Traceback" in (directory / "errors.log").read_text()
    assert "undo me" in Path("echo.md").read_text()
    assert formats.load(resume_path(root, "")) == h.history
    assert resume_path(root, session.id) == directory / "history.jsonl"
    assert main(["-p", "one"]) == 2


def test_latest_session_can_recover_from_a_journal_without_a_snapshot():
    root = Path("sessions")
    older = root / "20261201T010000Z_abc123"
    newer = root / "20261201T020000Z_abc123"
    formats.save(older / "messages.json", [])
    formats.save(newer / "history.jsonl", [{"role": "user", "content": "recover me"}])
    formats.save(root / "20261201T030000Z_abc123/history.jsonl", [])
    assert formats.load(resume_path(root, "")) == [{"role": "user", "content": "recover me"}]


def fail_write(*args):
    raise OSError("simulated write failure")


def test_failed_journal_cannot_restore_cleared_messages(monkeypatch):
    root = Path("sessions")
    session = Session(Settings(session_dir=str(root)))
    system = {"role": "system", "content": "rules"}
    previous = {"role": "user", "content": "cleared"}
    session.append(system)
    session.append(previous)
    session.snapshot([system, previous])

    monkeypatch.setattr("chatcomp.session.append_file", fail_write)
    session.replace([system])
    assert formats.load(resume_path(root, session.id)) == [system]
    session.finish([system])
    assert formats.load(resume_path(root, "")) == [system]


def test_first_append_after_recovery_survives_before_next_snapshot(monkeypatch):
    root = Path("sessions")
    session = Session(Settings(session_dir=str(root)))
    previous = {"role": "user", "content": "removed"}
    session.append(previous)
    session.snapshot([previous])
    with monkeypatch.context() as patch:
        patch.setattr("chatcomp.session.append_file", fail_write)
        session.replace([])

    # A crash after the next user message must not lose that message or undo the edit.
    new = {"role": "user", "content": "new request"}
    session.append(new)
    assert formats.load(resume_path(root, "")) == [new]
    assert formats.load(session.directory / "history.jsonl") == [new]


def test_session_disk_failures(monkeypatch):
    Path("occupied").touch()
    assert Session(Settings(session_dir="occupied")).directory is None
    s = Session(Settings())
    with monkeypatch.context() as patch:
        patch.setattr("chatcomp.session.append_file", fail_write)
        patch.setattr(formats, "atomic_write", fail_write)
        s.append({"role": "user", "content": "x"})
        s.snapshot([])
    s.snapshot([])
    assert formats.load(s.directory / "history.jsonl") == []


def test_terminal_and_completion(monkeypatch):
    assert completion("/he", "/he", 0) == "/help"
    ui = Terminal(Settings(theme="nerd", color="always"))
    assert "" in ui.prompt(1) and "\033[" in ui.prompt(1)
    monkeypatch.setenv("NO_COLOR", "1")
    assert "\033[" not in Terminal(Settings(theme="powerline")).prompt(2)


def test_tool_denial():
    tools = ToolSet(None, {"lookup": {}}, set())

    def call(name, arg):
        return asyncio.run(tools.call({"function": {"name": name, "arguments": arg}}, lambda *_: False))

    assert "declined" in call("lookup", "{}")
    assert "unavailable" in call("other", "{}")
    assert "JSON" in call("lookup", "[]")


@pytest.mark.parametrize("interruption", [asyncio.CancelledError, KeyboardInterrupt])
def test_interrupted_tool_round_keeps_results_and_closes_outstanding_calls(interruption, monkeypatch):
    settings = Settings(session_dir="sessions")
    session = Session(settings)
    manager = MessageHistoryManager()
    session.append(manager.history[0])
    chat = Chat(settings, session, Terminal(settings), SimpleNamespace(chat=False), manager)
    chat.add("user", "run three tools")
    calls = [
        {"id": name, "type": "function", "function": {"name": name, "arguments": "{}"}}
        for name in ("done", "interrupted", "queued")
    ]
    reply = Reply(TurnMetrics("fixture", "local", False), calls=calls)
    monkeypatch.setattr(chat, "_request", AsyncMock(return_value=reply))
    invoke = AsyncMock(side_effect=["completed result", interruption()])
    chat.tools = SimpleNamespace(call=invoke)
    with pytest.raises(interruption):
        asyncio.run(chat.send(None))
    results = manager.get_messages_by_role("tool")
    assert [m["tool_call_id"] for m in results] == ["done", "interrupted", "queued"]
    assert results[0]["content"] == "completed result"
    assert "unknown" in results[1]["content"].lower()
    assert "not run" in results[2]["content"].lower()
    assert invoke.await_count == 2
    assert formats.load(session.directory / "messages.json") == manager.history
    assert formats.load(resume_path(Path("sessions"), session.id)) == manager.history


def test_interactive_session(fake_client, monkeypatch, capsys):
    from contextlib import asynccontextmanager

    import openai

    fake = fake_client(pieces=["hello"])

    @asynccontextmanager
    async def client(**kwargs):
        yield fake

    monkeypatch.setattr(openai, "AsyncOpenAI", client)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setenv("CHATCOMP_API_KEY", "fake-key")
    lines = iter(
        [
            "be brief",
            "/model updated",
            "/metrics off",
            "first",
            "/save output.md",
            "/write answer.md",
            "/undo",
            "/load output.md",
            "/clear",
            "/exit",
        ]
    )
    monkeypatch.setattr("builtins.input", lambda: next(lines))
    assert main(["--theme", "nerd", "--color", "always"]) == 0
    result = capsys.readouterr()
    assert result.out == "hello\n" and "" in result.err
    assert Path("answer.md").read_text() == "hello"
    (request,) = fake.chat.completions.calls
    assert request["model"] == "updated"
    messages = formats.load(Path("output.md"))
    assert request["messages"] == messages[:2]
    assert [m["content"] for m in messages] == ["be brief", "first", "hello"]
    assert formats.load(resume_path(Path(".chatcomp/sessions"), "")) == messages[:1]
