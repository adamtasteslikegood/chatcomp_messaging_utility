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
    assert "Response Received!" in out
    assert "## assistant" in out
    assert client.chat.completions.calls[0]["stream"] is True
    assert client.chat.completions.calls[0]["model"] == "m"


def test_non_streaming_records_content(fake_client, capsys):
    client = fake_client(content="answer")
    m = _manager()
    result = asyncio.run(create_chat_completion(client, m, stream=False, model="m"))
    assert result == "answer"
    assert m.get_last_message() == {"role": "assistant", "content": "answer"}
    assert "## assistant\n\nanswer" in capsys.readouterr().out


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


def test_timeout_fails_open(fake_client, capsys):
    client = fake_client(hang=True)
    m = _manager()
    result = asyncio.run(create_chat_completion(client, m, stream=False, model="m", max_response_time_ms=200))
    assert result is None
    assert "Timeout" in capsys.readouterr().out


def test_empty_stream_adds_nothing(fake_client):
    client = fake_client(pieces=[])
    m = _manager()
    assert asyncio.run(create_chat_completion(client, m, stream=True, model="m")) is None
    assert len(m) == 2
