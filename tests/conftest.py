"""Shared fixtures: a fake AsyncOpenAI-shaped client so no test touches the network."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest


def _chunk(content):
    return SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=content))])


class FakeStream:
    def __init__(self, pieces):
        self._pieces = list(pieces)

    def __aiter__(self):
        return self

    async def __anext__(self):
        if not self._pieces:
            raise StopAsyncIteration
        return _chunk(self._pieces.pop(0))


class FakeCompletions:
    def __init__(self, *, pieces=None, content=None, exc=None, hang=False):
        self.pieces = pieces
        self.content = content
        self.exc = exc
        self.hang = hang
        self.calls = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.exc is not None:
            raise self.exc
        if self.hang:
            await asyncio.sleep(10)
        if kwargs.get("stream"):
            return FakeStream(self.pieces or [])
        message = SimpleNamespace(content=self.content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class FakeClient:
    def __init__(self, **kwargs):
        self.base_url = "http://fake.invalid/v1"
        self.chat = SimpleNamespace(completions=FakeCompletions(**kwargs))


@pytest.fixture
def fake_client():
    return FakeClient
