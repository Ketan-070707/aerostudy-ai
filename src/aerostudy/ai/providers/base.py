"""Common interface of the AI providers: the local Ollama now, online APIs in phase 6.

A provider streams chat answers, computes embeddings, lists its models and reports what an
answer cost (tokens, time). Every call may be stopped at once through a :class:`Cancellation`.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

from aerostudy.core.errors import AeroStudyError

_log = logging.getLogger(__name__)

Role = Literal["system", "user", "assistant"]


@dataclass(frozen=True)
class ChatMessage:
    role: Role
    content: str


@dataclass(frozen=True)
class ChatOptions:
    """Generation options. Defaults match Noor's loading options (ADR-008)."""

    num_ctx: int = 4096  # context window in tokens (question, passages, history and answer)
    num_thread: int = 4
    think: bool = False  # « reasoning » models: much slower on this computer (CLAUDE.md)
    num_predict: int | None = None  # longest answer, in tokens
    temperature: float | None = None


@dataclass(frozen=True)
class Usage:
    """What an answer cost. ``exact`` when the counters come from the provider itself."""

    prompt_tokens: int = 0
    answer_tokens: int = 0
    first_token_s: float | None = None  # wait before the first visible text, in seconds
    total_s: float = 0.0  # whole answer, in seconds
    load_s: float = 0.0  # part of the wait spent loading the model into memory, in seconds
    generation_s: float = 0.0  # time spent writing the answer, in seconds
    exact: bool = False

    @property
    def tokens_per_s(self) -> float | None:
        if self.generation_s <= 0 or self.answer_tokens <= 0:
            return None
        return self.answer_tokens / self.generation_s


@dataclass(frozen=True)
class ChatResult:
    text: str
    model: str
    usage: Usage


@dataclass(frozen=True)
class ModelInfo:
    name: str
    size_bytes: int = 0  # on disk


@dataclass(frozen=True)
class LoadedModel:
    name: str
    size_bytes: int = 0  # in memory
    expires_at: datetime | None = None  # None: kept until unloaded


@dataclass(frozen=True)
class PullProgress:
    status: str  # provider's own words (« pulling manifest »…), for the log only
    completed_bytes: int = 0
    total_bytes: int | None = None  # unknown until the provider has read the manifest

    @property
    def fraction(self) -> float | None:
        if not self.total_bytes:
            return None
        return min(1.0, self.completed_bytes / self.total_bytes)


class ProviderError(AeroStudyError):
    """An answer, a list or a download failed. ``partial`` keeps the text already shown."""

    default_message_key = "ai.error.failed"

    def __init__(
        self,
        detail: str = "",
        *,
        message_key: str | None = None,
        partial: str = "",
        **params: str | int | float,
    ) -> None:
        super().__init__(detail, message_key=message_key, **params)
        self.partial = partial


class Cancellation:
    """The Stop button. :meth:`cancel` may be called from any thread: the provider closes its
    connection at once, so a stop never waits for the next token (Échap < 1 s, SPEC §8.4)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cancelled = False
        self._closers: list[Callable[[], None]] = []

    @property
    def cancelled(self) -> bool:
        return self._cancelled

    def cancel(self) -> None:
        with self._lock:
            if self._cancelled:
                return
            self._cancelled = True
            closers, self._closers = self._closers, []
        for closer in closers:
            _close(closer)

    def on_cancel(self, closer: Callable[[], None]) -> Callable[[], None]:
        """Run ``closer`` when cancelled (at once if already). Returns the unregister function."""
        with self._lock:
            if not self._cancelled:
                self._closers.append(closer)
                return lambda: self._forget(closer)
        _close(closer)
        return lambda: None

    def _forget(self, closer: Callable[[], None]) -> None:
        with self._lock:
            if closer in self._closers:
                self._closers.remove(closer)


def _close(closer: Callable[[], None]) -> None:
    try:
        closer()
    except OSError as exc:  # the connection may already be gone
        _log.debug("Closing a stopped connection failed: %s", exc)


class Provider(Protocol):
    """What the assistant needs from any provider."""

    @property
    def name(self) -> str: ...

    def models(self) -> list[ModelInfo]:
        """Models the provider can use now."""
        ...

    def chat(
        self,
        model: str,
        messages: Sequence[ChatMessage],
        *,
        options: ChatOptions | None = None,
        on_text: Callable[[str], None] | None = None,
        cancel: Cancellation | None = None,
    ) -> ChatResult:
        """Stream an answer. ``on_text`` receives the whole visible text so far (from the
        calling thread). Raises :class:`ProviderError`, or ``TaskCancelledError`` when
        stopped."""
        ...

    def embed(self, model: str, texts: Sequence[str]) -> list[list[float]]:
        """One vector per text, in the same order."""
        ...

    def release(self) -> list[str]:
        """Free the memory this application took (models it loaded itself). Returns them."""
        ...


class LocalProvider(Provider, Protocol):
    """A provider running on this computer: its models can be downloaded and unloaded."""

    def loaded(self) -> list[LoadedModel]: ...

    def stop_all(self) -> None:
        """Stop every answer and download in progress (closing the application)."""
        ...

    def pull(
        self,
        model: str,
        progress: Callable[[PullProgress], None] | None = None,
        cancel: Cancellation | None = None,
    ) -> None:
        """Download a model. Only ever started by an explicit, confirmed user action."""
        ...
