"""config.load_settings reads the existing environment variable names at call time."""

from __future__ import annotations

from chatcomp.config import DEFAULT_BASE_URL, DEFAULT_MODEL, load_settings


def test_defaults_when_environment_is_empty():
    s = load_settings({})
    assert s.base_url == DEFAULT_BASE_URL
    assert s.model == DEFAULT_MODEL
    assert s.stream is True
    assert s.max_response_time_ms == 360_000
    assert s.api_key is None


def test_existing_variable_names_are_honored():
    s = load_settings(
        {
            "CHAT_COMPLETIONS_URL": "http://x/v1",
            "MODEL": "m",
            "STREAM": "off",
            "MAX_RESPONSE_TIME": "5",
            "HETZNER_INFERENCE_TOKEN": "k",
        }
    )
    assert (s.base_url, s.model, s.stream, s.max_response_time_ms, s.api_key) == (
        "http://x/v1",
        "m",
        False,
        5,
        "k",
    )


def test_values_are_read_at_call_time(monkeypatch):
    monkeypatch.setenv("MODEL", "first")
    assert load_settings().model == "first"
    monkeypatch.setenv("MODEL", "second")
    assert load_settings().model == "second"


def test_api_key_is_not_in_repr():
    s = load_settings({"HETZNER_INFERENCE_TOKEN": "secret-value"})
    assert s.api_key == "secret-value"
    assert "secret-value" not in repr(s)
