"""Public transcript CLI contract. Only invented messages enter these tests."""

import io
import json
import stat

import pytest

from chatcomp.cli import main
from chatcomp.formats import encode_markdown, load


@pytest.fixture
def run(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CHATCOMP_BASE_URL", "invalid provider URL")

    def invoke(*args, stdin="", status=0):
        monkeypatch.setattr("sys.stdin", io.StringIO(stdin))
        try:
            result = main(["transcript", *args])
        except SystemExit as exc:
            result = exc.code
        out, err = capsys.readouterr()
        assert result == status, err
        assert not (tmp_path / ".chatcomp").exists()
        if status == 2:
            assert not out and err
            return err
        assert not err
        return out

    return invoke


@pytest.mark.parametrize("wrapped", [False, True])
def test_markdown_accepts_messages_and_joins_text_without_losing_structure_in_archive(run, tmp_path, wrapped):
    messages = [
        {"role": "user", "content": "What?"},
        {"role": "assistant", "content": [{"type": "text", "text": "A\n"}, {"type": "text", "text": "B"}]},
        {"role": "tool", "tool_call_id": "t1", "content": "done"},
    ]
    data = json.dumps({"messages": messages} if wrapped else messages)
    assert run("markdown", stdin=data) == "## User\n\nWhat?\n\n## Assistant\n\nA\nB\n\n## Tool\n\ndone\n"
    assert run("markdown", "--style", "chatcomp", "-o", "archive.md", stdin=data) == ""
    assert load(tmp_path / "archive.md") == messages


def test_blocks_decode_chatcomp_framing_before_inspecting_only_selected_roles(run, tmp_path):
    path = tmp_path / "with spaces.md"
    path.write_text(
        encode_markdown(
            [
                {"role": "user", "content": "```py\nexample\n```"},
                {"role": "assistant", "content": "## user\n```Python file.py\r\nx = '```'\r\n```\r\n"},
                {
                    "role": "assistant",
                    "content": [
                        {"type": "text", "text": "```\nhello\n```"},
                        {"type": "image_url", "image_url": {"url": "```sh\nskip\n```"}},
                        {"type": "text", "text": "```c++\nint f();\n```"},
                    ],
                },
            ]
        )
    )
    data = run("blocks", str(path), "--role", "assistant")
    assert [json.loads(line) for line in data.splitlines()] == [
        {"lang": "python", "code": "x = '```'"},
        {"lang": "text", "code": "hello"},
        {"lang": "c++", "code": "int f();"},
    ]


def test_plain_markdown_keeps_nested_fences_and_indentation_and_ignores_inline_ticks(run):
    answer = "An inline ```example```.\n````md\n```sh\ntrue\n```\n`````\n  ~~~ts\n    x\n\n  ~~~"
    assert json.loads(run("blocks", "-", "--format", "json", stdin=answer)) == [
        {"lang": "md", "code": "```sh\ntrue\n```"},
        {"lang": "ts", "code": "  x\n"},
    ]


def test_plain_input_preserves_markdown_that_looks_like_a_chatcomp_export(run, tmp_path):
    source = tmp_path / "example.md"
    source.write_text("## Example\n\n```markdown\nx\n```\n")
    assert run("blocks", str(source)) == ""
    assert json.loads(run("blocks", str(source), "--input-format", "plain")) == {
        "lang": "markdown",
        "code": "x",
    }


@pytest.mark.parametrize("command", ["markdown", "blocks", "prepare", "serve"])
def test_help_includes_a_command_example(run, command):
    assert f"Try chatcomp transcript {command} " in " ".join(run(command, "--help").split())


def test_chatcomp_json_stdout_and_single_message_are_pipe_inputs(run):
    raw = {"content": "```β\n♥\n```", "session_id": "abc"}
    assert run("blocks", "--role", "assistant", "--format", "first", stdin=json.dumps(raw)) == "♥\n"
    single = {"role": "user", "content": "```json\n{}\n```"}
    assert run("blocks", stdin=json.dumps(single)) == '{"lang":"json","code":"{}"}\n'


def test_blocks_replay_replacements_and_skip_partial_journal_entries(run):
    entry = {"role": "assistant", "content": "```sh\nold\n```"}
    journal = "\n".join(
        json.dumps(item)
        for item in [
            entry,
            {"replace_history": [{"role": "assistant", "content": "```sh\nnew\n```"}]},
            {**entry, "ts": 1, "index": 1, "partial": True},
        ]
    )
    assert run("blocks", "--format", "concat", "--lang", "sh", stdin=journal) == "new\n"


@pytest.mark.parametrize(
    "fields",
    [
        {"partial": "false", "ts": 1, "index": 1},
        {"partial": True, "index": 1},
        {"partial": True, "ts": 1},
        {"partial": True, "ts": 1, "index": -1},
        {"partial": True, "ts": None, "index": 1},
        {"partial": True, "ts": 1, "index": 1, "content": None},
    ],
)
def test_invalid_partial_records_stop_extraction_even_when_other_messages_are_valid(run, fields):
    message = {"role": "assistant", "content": "```py\nx=1\n```"}
    damaged = json.dumps({**message, **fields})
    journal = json.dumps(message) + "\n" + damaged
    assert "line 2" in run("blocks", "--input-format", "jsonl", stdin=journal, status=2)
    assert "line 1" in run("blocks", stdin=damaged, status=2)


def test_raw_first_index_and_concat_never_mix_languages_or_overwrite(run, tmp_path):
    answer = "```py\nx = 1\n```\n```sh\nskip\n```\n```py\nprint(x)\n```\n"
    assert run("blocks", "--format", "first", "--lang", "PY", stdin=answer) == "x = 1\n"
    assert run("blocks", "--format", "first", "--index", "2", stdin=answer) == "skip\n"
    args = ("blocks", "--format", "concat", "--lang", "py", "-o", "out.py")
    assert run(*args, stdin=answer) == ""
    path = tmp_path / "out.py"
    assert path.read_bytes() == b"x = 1\n\nprint(x)\n"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    run(*args, stdin="```py\nchanged\n```", status=2)
    assert path.read_bytes() == b"x = 1\n\nprint(x)\n"
    run("blocks", "--format", "concat", stdin=answer, status=2)


def test_empty_selection_and_incomplete_code_never_create_artifacts(run, tmp_path):
    assert run("blocks", stdin="no code") == ""
    assert json.loads(run("blocks", "--format", "json", stdin="no code")) == []
    run("blocks", "--format", "first", "-o", "none", stdin="no code", status=2)
    broken = "```python\nvalid\n```\n```python\nunfinished"
    assert "unclosed" in run("blocks", "-o", "broken", stdin=broken, status=2).lower()
    assert not list(tmp_path.iterdir())


def test_invalid_jsonl_is_rejected_before_any_partial_output(run):
    text = '{"role":"assistant","content":"```sh\\nhello\\n```"}\nnot-json'
    error = run("blocks", "--input-format", "jsonl", stdin=text, status=2)
    assert "line 2" in error and "not-json" not in error


def test_prepare_formats_one_jsonl_record_without_running_code_or_exposing_other_messages(run, tmp_path):
    answer = "```python\nfrom pathlib import Path\nPath('ran').touch()\nx=1\n```"
    item = run("blocks", stdin=answer)
    data = json.loads(run("prepare", stdin=item))
    assert data["status"] == "prepared" and data["diagnostics"] == []
    assert data["lang"] == "python" and data["code"].endswith("x = 1\n")
    assert not (tmp_path / "ran").exists()
    assert "review" not in data
    run("prepare", stdin=item + item, status=2)
    run("prepare", stdin='{"lang":"sh","code":"true"}', status=2)
    run("prepare", stdin='{"lang":"python","code":" "}', status=2)


@pytest.mark.parametrize(
    ("code", "rule"), [("print(missing)  # noqa", "F821"), ("broken = (", "invalid-syntax")]
)
def test_lint_or_parse_failure_holds_code_before_any_request(run, tmp_path, code, rule):
    spec = tmp_path / "task.md"
    spec.write_text("Add a number")
    data = json.loads(
        run("prepare", "--review", str(spec), stdin=json.dumps({"lang": "py", "code": code}), status=1)
    )
    assert data["status"] == "hold"
    assert data["diagnostics"][0]["rule"] == rule
    assert data["diagnostics"][0]["line"] >= 1
    assert "review" not in data


def test_cli_inventory_uses_same_indices_after_role_filter_without_code(run):
    source = json.dumps(
        [
            {"role": "user", "content": "```python\nnot included\n```"},
            {"role": "assistant", "content": "```sh\nsh\n```\n```python\nnext\n```"},
        ]
    )
    raw = run("blocks", "--role", "assistant", "--lang", "python", "-f", "list", stdin=source)
    assert json.loads(raw) == [{"index": 2, "message": 1, "role": "assistant", "lang": "python", "chars": 4}]
    assert run("blocks", "--role", "assistant", "--index", "2", "-f", "first", stdin=source) == "next\n"


def test_server_cannot_take_protocol_input_as_a_transcript(run, tmp_path):
    assert "stdin" in run("serve", "-", stdin="protocol", status=2)
    (tmp_path / "a.md").write_text("hello")
    assert "positive" in run("serve", "a.md", "--max-chars", "0", status=2)
    assert "directory" in run("serve", "a.md", "--output-dir", "a.md", status=2)
