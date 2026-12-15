"""A deterministic provider for tests: scripted answers, errors and downloads, no network."""

from __future__ import annotations

import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from aerostudy.ai.providers.base import (
    Cancellation,
    ChatMessage,
    ChatOptions,
    ChatResult,
    LoadedModel,
    ModelInfo,
    ProviderError,
    PullProgress,
    Usage,
)
from aerostudy.core.errors import TaskCancelledError


@dataclass
class FakeProvider:
    chunks: list[str] = field(default_factory=lambda: ["Réponse ", "de ", "test."])
    installed: list[str] = field(default_factory=lambda: ["qwen3.5:4b", "bge-m3:latest"])
    error: ProviderError | None = None
    gate: threading.Event | None = None  # when set, each chunk waits for it (Stop tests)
    pull_steps: int = 3
    calls: list[tuple[str, list[ChatMessage]]] = field(
        default_factory=list[tuple[str, list[ChatMessage]]]
    )
    pulled: list[str] = field(default_factory=list[str])
    released: int = 0
    stopped: bool = False
    loaded_models: list[str] = field(default_factory=list[str])

    @property
    def name(self) -> str:
        return "fake"

    def models(self) -> list[ModelInfo]:
        return [ModelInfo(n, 1000) for n in self.installed]

    def loaded(self) -> list[LoadedModel]:
        return [LoadedModel(n) for n in self.loaded_models]

    def chat(
        self,
        model: str,
        messages: Sequence[ChatMessage],
        *,
        options: ChatOptions | None = None,
        on_text: Callable[[str], None] | None = None,
        cancel: Cancellation | None = None,
    ) -> ChatResult:
        self.calls.append((model, list(messages)))
        if not model:
            raise ProviderError("no model", message_key="ai.error.no_model")
        if model not in self.installed:
            raise ProviderError("missing", message_key="ai.error.model_missing")
        if self.error is not None:
            raise self.error
        text = ""
        for chunk in self.chunks:
            if self.gate is not None:
                self.gate.wait(5)
            if cancel is not None and cancel.cancelled:
                raise TaskCancelledError("stopped")
            text += chunk
            if on_text is not None:
                on_text(text)
        if model not in self.loaded_models:
            self.loaded_models.append(model)
        usage = Usage(12, len(self.chunks), 0.25, 1.0, 0.5, 0.5, exact=True)
        return ChatResult(text.strip(), model, usage)

    def embed(self, model: str, texts: Sequence[str]) -> list[list[float]]:
        return [[1.0, 0.0] for _ in texts]

    def stop_all(self) -> None:
        self.stopped = True
        if self.gate is not None:
            self.gate.set()

    def release(self) -> list[str]:
        self.released += 1
        freed, self.loaded_models = self.loaded_models, []
        return freed

    def pull(
        self,
        model: str,
        progress: Callable[[PullProgress], None] | None = None,
        cancel: Cancellation | None = None,
    ) -> None:
        if self.error is not None:
            raise self.error
        for step in range(1, self.pull_steps + 1):
            if self.gate is not None:
                self.gate.wait(5)
            if cancel is not None and cancel.cancelled:
                raise TaskCancelledError("stopped")
            if progress is not None:
                progress(PullProgress("pulling", step * 100, self.pull_steps * 100))
        self.pulled.append(model)
        self.installed.append(model)
