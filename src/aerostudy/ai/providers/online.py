"""Optional text-only providers. No automatic routing, retries, redirects or embeddings."""

from __future__ import annotations

import contextlib
import http.client
import json
import re
import socket
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from typing import cast

from aerostudy.ai.budget import Budget, pricing
from aerostudy.ai.providers.base import (
    Cancellation,
    ChatMessage,
    ChatOptions,
    ChatResult,
    ModelInfo,
    ProviderError,
    Usage,
)
from aerostudy.core.errors import TaskCancelledError
from aerostudy.security.credentials import CredentialError, Credentials


@dataclass(frozen=True)
class Preview:
    """One exact request before credentials are accessed. Never log the body."""

    provider: str
    host: str
    path: str
    model: str
    body: bytes = field(repr=False)
    inputs: int
    outputs: int

    @property
    def cost(self) -> int:
        return pricing().cost(self.provider, self.model, self.inputs, self.outputs)


Permit = Callable[[Preview], bool]
MAX_EVENT = 1_048_576
MAX_BYTES = 16 * MAX_EVENT


def _object(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError
    return cast(dict[str, object], value)


def _events(response: http.client.HTTPResponse) -> Iterator[dict[str, object]]:
    lines: list[bytes] = []
    size = total = 0
    while line := response.readline(MAX_EVENT + 1):
        total += len(line)
        size += len(line)
        if size > MAX_EVENT or total > MAX_BYTES:
            raise ValueError
        line = line.rstrip(b"\r\n")
        if line.startswith(b"data:"):
            lines.append(line[5:].lstrip(b" "))
        elif not line:
            if lines:
                yield _object(json.loads(b"\n".join(lines)))
                lines.clear()
            size = 0


def _count(usage: dict[str, object], key: str) -> int | None:
    n = usage.get(key)
    if n is None:
        return None
    if type(n) is not int or n < 0:
        raise ValueError
    return n


def _stop(conn: http.client.HTTPSConnection) -> None:
    if conn.sock is not None:
        with contextlib.suppress(OSError):
            conn.sock.shutdown(socket.SHUT_RDWR)
    conn.close()


class _Online:
    name: str
    host: str
    path: str

    def __init__(
        self,
        *,
        credentials: Credentials | None = None,
        permit: Permit | None = None,
        budget: Budget | None = None,
    ) -> None:
        self.credentials = credentials or Credentials()
        self.permit = permit
        self.budget = budget

    def _headers(self, key: str) -> dict[str, str]:
        raise NotImplementedError

    def _body(
        self, model: str, messages: tuple[ChatMessage, ...], options: ChatOptions
    ) -> dict[str, object]:
        raise NotImplementedError

    def _authorize(self, preview: Preview) -> dict[str, str]:
        if self.permit is None or self.permit(preview) is not True:
            raise ProviderError(message_key="online.disabled")
        try:
            key = self.credentials.read(self.name)
        except CredentialError as exc:
            raise ProviderError(message_key=exc.message_key) from None
        return {"Content-Type": "application/json", **self._headers(key)}

    @staticmethod
    def _response(connection: http.client.HTTPSConnection) -> http.client.HTTPResponse:
        response = connection.getresponse()
        if response.status in (401, 403):
            raise ProviderError(message_key="online.denied")
        if response.status == 429:
            raise ProviderError(message_key="online.limit")
        if response.status != 200:
            raise ProviderError(message_key="online.failed")
        return response

    def models(self) -> list[ModelInfo]:
        preview = Preview(self.name, self.host, "/v1/models", "", b"", 0, 0)
        headers = self._authorize(preview)
        connection = http.client.HTTPSConnection(preview.host, timeout=15)
        try:
            connection.request("GET", preview.path, headers=headers)
            raw = self._response(connection).read(MAX_EVENT + 1)
            if len(raw) > MAX_EVENT:
                raise ValueError
            data = _object(json.loads(raw)).get("data")
            if not isinstance(data, list):
                raise ValueError
            result: list[ModelInfo] = []
            for row in cast(list[object], data):
                name = _object(row).get("id")
                if isinstance(name, str) and name and name.isprintable() and len(name) <= 200:
                    result.append(ModelInfo(name))
            return result
        except (ValueError, OSError, http.client.HTTPException, RecursionError):
            pass
        finally:
            connection.close()
        raise ProviderError(message_key="online.failed")

    def prepare(self, model: str, items: tuple[ChatMessage, ...], opts: ChatOptions) -> Preview:
        """Render the immutable request locally, before credential or network access."""
        rendered = json.dumps(self._body(model, items, opts), ensure_ascii=False, indent=2)
        # Keep bidirectional controls and Unicode line separators visible in the JSON preview.
        request = re.sub(
            r"[\u061c\u200e\u200f\u2028-\u202e\u2066-\u2069]",
            lambda m: json.dumps(m[0])[1:-1],
            rendered,
        ).encode()
        return Preview(
            self.name,
            self.host,
            self.path,
            model,
            request,
            len(request) + 256 + 32 * len(items),
            opts.num_predict or 1024,
        )

    def chat(
        self,
        model: str,
        messages: Sequence[ChatMessage],
        *,
        options: ChatOptions | None = None,
        on_text: Callable[[str], None] | None = None,
        cancel: Cancellation | None = None,
    ) -> ChatResult:
        token = cancel or Cancellation()
        if token.cancelled:
            raise TaskCancelledError()
        opts = options or ChatOptions()
        items = tuple(messages)
        if (
            not model.strip()
            or not items
            or (opts.num_predict is not None and opts.num_predict <= 0)
        ):
            raise ProviderError(message_key="online.invalidRequest")
        if self.budget is None:
            raise ProviderError(message_key="online.disabled")
        preview = self.prepare(model, items, opts)
        headers = self._authorize(preview)
        connection = http.client.HTTPSConnection(preview.host, timeout=90)
        unregister = token.on_cancel(lambda: _stop(connection))
        started = time.monotonic()
        first: float | None = None
        text = ""
        usage: dict[str, object] = {}
        try:
            if token.cancelled:
                raise TaskCancelledError()
            # Text-only request: reserve one token per serialized byte plus framing.
            ticket = self.budget.reserve(
                preview.provider, preview.model, preview.inputs, preview.outputs
            )
            if token.cancelled:
                self.budget.settle(ticket, Usage(exact=True))
                raise TaskCancelledError()
            connection.request("POST", preview.path, body=preview.body, headers=headers)
            for event in _events(self._response(connection)):
                if token.cancelled:
                    raise TaskCancelledError()
                kind = event.get("type")
                if kind in ("error", "response.failed", "response.incomplete"):
                    break
                delta, done = self._parse(event, usage)
                if delta:
                    if first is None:
                        first = time.monotonic() - started
                    text += delta
                    if on_text:
                        on_text(text)
                    if token.cancelled:
                        raise TaskCancelledError()
                if done:
                    inputs = _count(usage, "input_tokens")
                    outputs = _count(usage, "output_tokens")
                    if self.name == "anthropic" and inputs is not None:
                        inputs += sum(
                            _count(usage, k) or 0
                            for k in ("cache_creation_input_tokens", "cache_read_input_tokens")
                        )
                    elapsed = time.monotonic() - started
                    result = ChatResult(
                        text,
                        model,
                        Usage(
                            inputs or 0,
                            outputs or 0,
                            first,
                            elapsed,
                            generation_s=elapsed - (first or 0),
                            exact=inputs is not None and outputs is not None,
                        ),
                    )
                    self.budget.settle(ticket, result.usage)
                    return result
        except (ValueError, OSError, http.client.HTTPException, RecursionError):
            pass
        finally:
            unregister()
            connection.close()
        if token.cancelled:
            raise TaskCancelledError()
        raise ProviderError(message_key="online.failed", partial=text)

    def _parse(self, event: dict[str, object], usage: dict[str, object]) -> tuple[str, bool]:
        raise NotImplementedError

    def embed(self, model: str, texts: Sequence[str]) -> list[list[float]]:
        raise ProviderError(message_key="online.localEmbeddings")

    def release(self) -> list[str]:
        return []


class OpenAIProvider(_Online):
    name = "openai"
    host = "api.openai.com"
    path = "/v1/responses"

    def _headers(self, key: str) -> dict[str, str]:
        return {"Authorization": "Bearer " + key}

    def _body(
        self, model: str, messages: tuple[ChatMessage, ...], options: ChatOptions
    ) -> dict[str, object]:
        return {
            "model": model,
            "store": False,
            "stream": True,
            "max_output_tokens": options.num_predict or 1024,
            "input": [{"role": m.role, "content": m.content} for m in messages],
        }

    def _parse(self, event: dict[str, object], usage: dict[str, object]) -> tuple[str, bool]:
        kind = event.get("type")
        if kind == "response.completed":
            response = _object(event.get("response"))
            usage.update(_object(response.get("usage") or {}))
            return "", True
        if kind in ("response.output_text.delta", "response.refusal.delta"):
            delta = event.get("delta")
            if not isinstance(delta, str):
                raise ValueError
            return delta, False
        return "", False


class AnthropicProvider(_Online):
    name = "anthropic"
    host = "api.anthropic.com"
    path = "/v1/messages"

    def _headers(self, key: str) -> dict[str, str]:
        return {"x-api-key": key, "anthropic-version": "2026-10-21"}

    def _body(
        self, model: str, messages: tuple[ChatMessage, ...], options: ChatOptions
    ) -> dict[str, object]:
        body: dict[str, object] = {
            "model": model,
            "stream": True,
            "max_tokens": options.num_predict or 1024,
            "messages": [
                {"role": m.role, "content": m.content} for m in messages if m.role != "system"
            ],
        }
        system = "\n\n".join(m.content for m in messages if m.role == "system")
        if system:
            body["system"] = system
        return body

    def _parse(self, event: dict[str, object], usage: dict[str, object]) -> tuple[str, bool]:
        kind = event.get("type")
        if kind == "message_start":
            usage.update(_object(_object(event.get("message")).get("usage") or {}))
            usage.pop("output_tokens", None)
        if kind == "message_delta":
            usage.update(_object(event.get("usage") or {}))
        if kind == "content_block_delta":
            delta = _object(event.get("delta"))
            if delta.get("type") == "text_delta":
                value = delta.get("text")
                if not isinstance(value, str):
                    raise ValueError
                return value, False
        return "", kind == "message_stop"
