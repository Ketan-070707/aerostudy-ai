"""Fixtures of the AI tests: a fake Ollama, never the real one."""

from collections.abc import Iterator

import pytest

from tests.ai.fake_ollama import FakeOllama, serve


@pytest.fixture
def fake_ollama_server() -> Iterator[FakeOllama]:
    yield from serve()
