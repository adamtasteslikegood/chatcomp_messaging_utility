"""Characterization tests for MessageHistoryManager persistence and delegation."""

from __future__ import annotations

import json

from chatcomp import MessageHistory, MessageHistoryManager


def test_manager_shares_the_wrapped_history():
    h = MessageHistory("s")
    m = MessageHistoryManager(h)
    m.add_message("user", "hi")
    assert h.get_last_message() == {"role": "user", "content": "hi"}
    assert m.count_messages() == 2
    assert m.get_messages() is h.history


def test_save_and_load_round_trip(tmp_path):
    m = MessageHistoryManager(MessageHistory("s"))
    m.add_message("user", "héllo")
    path = tmp_path / "sub" / "out.json"
    m.save_messages_to_file(str(path))
    assert json.loads(path.read_text(encoding="utf-8")) == m.get_messages()

    other = MessageHistoryManager()
    other.load_history_from_file(str(path))
    assert other.get_messages() == m.get_messages()


def test_export_history_into_directory(tmp_path):
    m = MessageHistoryManager(MessageHistory("s"))
    target = tmp_path / "exports"
    result = m.export_history(str(target) + "/")
    assert result == m.get_messages()
    assert json.loads((target / "messages.json").read_text()) == m.get_messages()


def test_export_history_without_path_returns_messages():
    m = MessageHistoryManager(MessageHistory("s"))
    assert m.export_history() == m.get_messages()


def test_status_tuple():
    m = MessageHistoryManager(MessageHistory("s"))
    assert m.get_status() == (True, True, True, False)
