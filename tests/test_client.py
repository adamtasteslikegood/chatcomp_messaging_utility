"""Characterization tests for create_chat_completion against a fake client."""

from __future__ import annotations

import asyncio

from chatcomp import MessageHistory, MessageHistoryManager
from chatcomp.client import create_chat_completion


def _manager():
    m = MessageHistoryManager(MessageHistory("s"))
    m.add_message("user", "hi")
    return m


def test_streaming_consolidates_chunks_into_history(fake_client, capsys):
    client = fake_client(pieces=["Hel", "lo", None, " world"])
    m = _manager()
    result = asyncio.run(create_chat_completion(client, m, stream=True, model="m"))
    assert result == "Hello world"
    assert m.get_last_message() == {"role": "assistant", "content": "Hello world"}
    out = capsys.readouterr().out
    assert out == "Hello world\n"
    assert client.chat.completions.calls[0]["stream"] is True
    assert client.chat.completions.calls[0]["model"] == "m"


def test_non_streaming_records_content(fake_client, capsys):
    client = fake_client(content="answer")
    m = _manager()
    result = asyncio.run(create_chat_completion(client, m, stream=False, model="m"))
    assert result == "answer"
    assert m.get_last_message() == {"role": "assistant", "content": "answer"}
    assert capsys.readouterr().out == "answer\n"


def test_plain_string_source_is_sent_as_user_message(fake_client):
    client = fake_client(content="ok")
    result = asyncio.run(create_chat_completion(client, "ping", stream=False, model="m"))
    assert result == "ok"
    assert client.chat.completions.calls[0]["messages"] == [{"role": "user", "content": "ping"}]


def test_api_error_fails_open(fake_client):
    client = fake_client(exc=ConnectionError("down"))
    m = _manager()
    before = list(m.get_messages())
    assert asyncio.run(create_chat_completion(client, m, stream=True, model="m")) is None
    assert m.get_messages() == before


def test_timeout_fails_open(fake_client, capsys, caplog):
    client = fake_client(hang=True)
    m = _manager()
    result = asyncio.run(create_chat_completion(client, m, stream=False, model="m", max_response_time_ms=200))
    assert result is None
    assert "Timeout" in capsys.readouterr().err + caplog.text


def test_empty_stream_adds_nothing(fake_client):
    client = fake_client(pieces=[])
    m = _manager()
    assert asyncio.run(create_chat_completion(client, m, stream=True, model="m")) is None
    assert len(m) == 2


def test_cancelled_stream_preserves_partial_only(fake_client):
    from types import SimpleNamespace

    import pytest

    from chatcomp.client import complete

    async def interrupted():
        yield SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="in flight"))])
        raise asyncio.CancelledError

    async def send(**kwargs):
        return interrupted()

    client = fake_client()
    client.chat.completions.create = send
    manager = _manager()
    partial = []
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(complete(client, manager, on_partial=partial.append))
    assert partial == ["in flight"]
    assert manager.get_last_message()["role"] == "user"


def test_structured_content_replays_without_flattening(fake_client, tmp_path, capsys):
    parts = [
        {"type": "text", "text": "See "},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64,AA=="}},
    ]
    manager = _manager()
    client = fake_client(content=parts)
    asyncio.run(create_chat_completion(client, manager, stream=False))
    assert capsys.readouterr().out == "See [image_url]\n"
    path = tmp_path / "reply.md"
    manager.save_history_to_file(path)
    loaded = MessageHistoryManager().load_history_from_file(path)
    loaded.add_message("user", "continue")
    asyncio.run(create_chat_completion(client, loaded, stream=False))
    assert client.chat.completions.calls[-1]["messages"][-2]["content"] == parts
