"""Characterization tests for MessageHistory. They pin current behaviour, quirks included."""

from __future__ import annotations

from chatcomp import MessageHistory


def test_default_system_prompt():
    h = MessageHistory()
    assert h.get_messages() == [
        {"role": "system", "content": "You are a helpful assistant, specializing in coding."}
    ]


def test_custom_system_prompt_and_add():
    h = MessageHistory("sys")
    h.add_message("user", "hi")
    assert len(h) == 2
    assert h.get_last_message() == {"role": "user", "content": "hi"}
    assert h.get_messages_by_role("user") == [{"role": "user", "content": "hi"}]
    assert h[1] == {"role": "user", "content": "hi"}
    assert h[99] is None


def test_set_system_message_replaces_and_moves_to_front():
    h = MessageHistory("old")
    h.add_message("user", "hi")
    h.add_message("system", "stray")
    h.set_system_message("new")
    assert h.get_messages() == [
        {"role": "system", "content": "new"},
        {"role": "user", "content": "hi"},
    ]
    assert h.get_system_message() == {"role": "system", "content": "new"}


def test_remove_and_clear():
    h = MessageHistory("s")
    h.add_message("user", "a")
    assert h.remove_message_by_index(1) is True
    assert h.remove_message_by_index(5) is False
    h.clear_history()
    assert len(h) == 0
    assert h.get_last_message() is None


def test_delete_does_not_mutate_shared_list():
    shared = [{"role": "user", "content": "keep"}]
    h = MessageHistory()
    h.history = shared
    del h
    assert shared == [{"role": "user", "content": "keep"}]


def test_add_currently_mutates_left_operand():
    # Pinned on purpose: whether `+` should return a new instance is an open decision.
    a = MessageHistory("a")
    b = MessageHistory("b")
    result = a + b
    assert result is a
    assert len(a) == 2


def test_mul_returns_new_history():
    h = MessageHistory("s")
    tripled = h * 3
    assert tripled is not h
    assert len(tripled) == 3
    assert len(h) == 1


def test_call_adds_role_content_pairs():
    h = MessageHistory("s")
    h([("user", "a"), ("assistant", "b")])
    assert [m["role"] for m in h] == ["system", "user", "assistant"]
