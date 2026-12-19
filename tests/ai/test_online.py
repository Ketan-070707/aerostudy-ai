"""Protocol tests with an in-memory HTTPS double. No credential or network access."""

import io
import json
from pathlib import Path

import pytest

from aerostudy.ai.budget import Budget
from aerostudy.ai.providers.base import (
    Cancellation,
    ChatMessage,
    ChatOptions,
    Provider,
    ProviderError,
)
from aerostudy.ai.providers.online import AnthropicProvider, OpenAIProvider, Preview
from aerostudy.core.errors import TaskCancelledError
from aerostudy.security.credentials import Credentials
from tests.security.test_credentials import Memory

MESSAGES = (ChatMessage("system", "style"), ChatMessage("user", "question"))


class Wire:
    budget: Budget

    def __init__(self) -> None:
        self.host = ""
        self.status = 200
        self.payload = b""
        self.path = ""
        self.headers: dict[str, str] = {}
        self.body = b""
        self.closed = False
        self.sock = None

    def connect(self, host: str, timeout: int) -> "Wire":
        self.host = host
        return self

    def request(
        self, method: str, path: str, body: bytes = b"", *, headers: dict[str, str]
    ) -> None:
        self.path = path
        self.headers = headers
        self.body = body

    def getresponse(self) -> "Response":
        return Response(self.payload, self.status)

    def close(self) -> None:
        self.closed = True

    def stream(self, *events: dict[str, object]) -> None:
        self.payload = b": heartbeat\n\n" + b"".join(
            b"data: " + json.dumps(e).encode() + b"\r\n\r\n" for e in events
        )


class Response(io.BytesIO):
    def __init__(self, payload: bytes, status: int) -> None:
        super().__init__(payload)
        self.status = status


@pytest.fixture
def wire(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Wire:
    result = Wire()
    result.budget = Budget(tmp_path)
    result.budget.configure(100, 100)
    monkeypatch.setattr("http.client.HTTPSConnection", result.connect)
    return result


def allow(preview: Preview) -> bool:
    return True


def enabled(wire: Wire, kind: type[OpenAIProvider] | type[AnthropicProvider]) -> Provider:
    vault = Memory()
    keys = Credentials(lambda: vault)
    keys.save(kind.name, "sensitive-marker")
    return kind(credentials=keys, permit=allow, budget=wire.budget)


@pytest.mark.parametrize("kind", [OpenAIProvider, AnthropicProvider])
def test_closed_by_default(
    kind: type[OpenAIProvider] | type[AnthropicProvider], wire: Wire
) -> None:
    provider = kind()
    with pytest.raises(ProviderError) as err:
        provider.chat("demo", MESSAGES)
    assert err.value.message_key == "online.disabled"
    with pytest.raises(ProviderError):
        provider.models()
    with pytest.raises(ProviderError):
        enabled(wire, kind).embed("demo", ["document"])
    assert not wire.host
    wire.payload = b'{"data":[{"id":"demo"}]}'
    assert enabled(wire, kind).models()[0].name == "demo"
    assert wire.path == "/v1/models" and wire.closed


def test_openai_response(wire: Wire) -> None:
    wire.stream(
        {"type": "response.output_text.delta", "delta": "a"},
        {"type": "response.output_text.delta", "delta": "b"},
        {
            "type": "response.completed",
            "response": {"usage": {"input_tokens": 8, "output_tokens": 2}},
        },
    )
    seen: list[str] = []
    result = enabled(wire, OpenAIProvider).chat(
        "demo", MESSAGES, options=ChatOptions(num_predict=99), on_text=seen.append
    )
    assert wire.host == "api.openai.com" and wire.path == "/v1/responses"
    assert wire.headers["Authorization"] == "Bearer sensitive-marker"
    data = json.loads(wire.body)
    assert data["store"] is False and data["max_output_tokens"] == 99
    assert data["input"][0] == {"role": "system", "content": "style"}
    assert seen == ["a", "ab"] and result.text == "ab"
    assert (
        result.usage.exact and result.usage.prompt_tokens == 8 and result.usage.answer_tokens == 2
    )


def test_anthropic_response(wire: Wire) -> None:
    wire.stream(
        {
            "type": "message_start",
            "message": {
                "usage": {"input_tokens": 4, "cache_read_input_tokens": 7, "output_tokens": 1}
            },
        },
        {"type": "content_block_delta", "delta": {"type": "thinking_delta", "thinking": "hidden"}},
        {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "visible"}},
        {"type": "message_delta", "usage": {"output_tokens": 4}},
        {"type": "message_stop"},
    )
    result = enabled(wire, AnthropicProvider).chat("demo", MESSAGES)
    assert wire.host == "api.anthropic.com" and wire.path == "/v1/messages"
    assert wire.headers["x-api-key"] == "sensitive-marker"
    data = json.loads(wire.body)
    assert data["system"] == "style" and data["messages"] == [
        {"role": "user", "content": "question"}
    ]
    assert result.text == "visible"
    assert (
        result.usage.exact and result.usage.prompt_tokens == 11 and result.usage.answer_tokens == 4
    )


@pytest.mark.parametrize("status", [200, 302, 401, 403, 429, 500])
def test_fail_closed(wire: Wire, status: int) -> None:
    wire.status = status
    wire.stream({"type": "error", "error": {"detail": "sensitive-marker"}})
    with pytest.raises(ProviderError) as err:
        enabled(wire, OpenAIProvider).chat("demo", MESSAGES)
    assert wire.closed and "sensitive-marker" not in str(err.value)


def test_partial_and_stop(wire: Wire) -> None:
    wire.stream({"type": "response.output_text.delta", "delta": "partial"})
    with pytest.raises(ProviderError) as err:
        enabled(wire, OpenAIProvider).chat("demo", MESSAGES)
    assert err.value.partial == "partial"
    assert wire.budget.snapshot().month.held > 0
    token = Cancellation()
    with pytest.raises(TaskCancelledError):
        enabled(wire, OpenAIProvider).chat(
            "demo", MESSAGES, on_text=lambda _: token.cancel(), cancel=token
        )
    assert wire.closed
    wire.host = ""
    with pytest.raises(TaskCancelledError):
        enabled(wire, AnthropicProvider).chat("demo", MESSAGES, cancel=token)
    assert not wire.host


@pytest.mark.parametrize("data", [b"data: broken\n\n", b"data: []\n\n", b"data: " + b"x" * 1048576])
def test_bad_event(wire: Wire, data: bytes) -> None:
    wire.payload = data
    with pytest.raises(ProviderError):
        enabled(wire, AnthropicProvider).chat("demo", MESSAGES)
    assert wire.closed


def test_missing_usage_is_not_exact(wire: Wire) -> None:
    wire.stream({"type": "response.completed", "response": {}})
    result = enabled(wire, OpenAIProvider).chat("demo", MESSAGES)
    assert not result.usage.exact
    assert wire.budget.snapshot().today.held > 0


def test_rejected_operation_never_reads_secret(wire: Wire) -> None:
    def forbidden() -> Memory:
        pytest.fail("unexpected vault access")

    provider = AnthropicProvider(credentials=Credentials(forbidden))
    with pytest.raises(ProviderError):
        provider.chat("demo", MESSAGES)
    assert not wire.host


def test_budget_blocks_before_http_and_keeps_spending(wire: Wire) -> None:
    provider = enabled(wire, OpenAIProvider)
    wire.budget.configure(0, 100)
    with pytest.raises(ProviderError) as err:
        provider.chat("demo", MESSAGES)
    assert err.value.message_key == "online.dailyBlocked"
    assert not wire.path
    wire.budget.configure(100, 100)
    wire.stream(
        {
            "type": "response.completed",
            "response": {"usage": {"input_tokens": 8, "output_tokens": 2}},
        }
    )
    provider.chat("demo", MESSAGES)
    day = wire.budget.snapshot().today
    assert (day.held, day.used, day.inputs, day.outputs) == (0, 24800, 8, 2)
    assert b"question" not in wire.budget.path.read_bytes()


@pytest.mark.parametrize("kind", [OpenAIProvider, AnthropicProvider])
def test_each_exact_body_needs_consent(
    kind: type[OpenAIProvider] | type[AnthropicProvider], wire: Wire
) -> None:
    vault = Memory()
    keys = Credentials(lambda: vault)
    keys.save(kind.name, "sensitive-marker")
    previews: list[Preview] = []

    def permit(preview: Preview) -> bool:
        previews.append(preview)
        return len(previews) == 2

    provider = kind(credentials=keys, permit=permit, budget=wire.budget)
    for i in range(3):
        if i == 1:
            wire.stream(
                {"type": "message_stop"}
                if kind is AnthropicProvider
                else {"type": "response.completed", "response": {}}
            )
            provider.chat("demo", MESSAGES)
            assert (
                previews[i].body == wire.body
                and previews[i].host == wire.host
                and previews[i].path == wire.path
            )
            assert previews[i].cost == wire.budget.snapshot().today.held
            wire.path = ""
        else:
            before = wire.budget.snapshot()
            with pytest.raises(ProviderError):
                provider.chat("demo", MESSAGES)
            assert not wire.path and before == wire.budget.snapshot()
    assert len(previews) == 3
    assert b"sensitive-marker" not in previews[0].body
    assert "question" not in repr(previews)
