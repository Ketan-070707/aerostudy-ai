"""Text embeddings computed by the local Ollama (``POST /api/embed``).

Passages of the student's courses are sent, so the URL must be local: a remote Ollama is
refused (nothing leaves the computer without an explicit action, CLAUDE.md rule 4). The
model name always comes from the settings, never from the code (ADR-009).
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from collections.abc import Sequence
from typing import Final, Protocol, cast

from aerostudy.ai.local import is_local_url
from aerostudy.core.errors import AeroStudyError

_log = logging.getLogger(__name__)

EMBED_TIMEOUT_S: Final = 300.0  # the first call also loads the model
KEEP_ALIVE: Final = "2m"  # small model, released soon after indexing (one big model at a time)
MAX_TEXT_CHARS: Final = 4000  # a passage is about 800 characters; longer input is cut


class EmbeddingError(AeroStudyError):
    """Embeddings could not be computed (Ollama stopped, model missing, remote URL…)."""

    default_message_key = "search.semantic.unavailable"


class Embedder(Protocol):
    @property
    def model(self) -> str: ...

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """One vector per text, in the same order."""
        ...


class OllamaEmbedder:
    def __init__(
        self,
        base_url: str,
        model: str,
        num_thread: int = 4,
        timeout: float = EMBED_TIMEOUT_S,
    ) -> None:
        if not model:
            raise EmbeddingError(
                "no embedding model chosen", message_key="search.semantic.no_model"
            )
        if not is_local_url(base_url):
            raise EmbeddingError(
                f"Ollama URL is not local: {base_url}", message_key="search.semantic.not_local"
            )
        self._url = base_url.rstrip("/") + "/api/embed"
        self._model = model
        self._num_thread = num_thread
        self._timeout = timeout

    @property
    def model(self) -> str:
        return self._model

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        body = {
            "model": self._model,
            "input": [t[:MAX_TEXT_CHARS] for t in texts],
            "truncate": True,
            "keep_alive": KEEP_ALIVE,
            "options": {"num_thread": self._num_thread},
        }
        request = urllib.request.Request(
            self._url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        started = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                payload: object = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            key = "search.semantic.model_missing" if exc.code == 404 else "search.semantic.failed"
            raise EmbeddingError(f"Ollama answered {exc.code}: {detail}", message_key=key) from exc
        except (OSError, ValueError) as exc:  # URLError, timeouts, bad JSON
            raise EmbeddingError(
                f"Ollama not reachable: {exc}", message_key="search.semantic.unavailable"
            ) from exc
        vectors = parse_embeddings(payload, len(texts))
        _log.debug(
            "Embedded %d text(s) with %s in %.0f ms",
            len(texts),
            self._model,
            (time.perf_counter() - started) * 1000,
        )
        return vectors


def parse_embeddings(payload: object, expected: int) -> list[list[float]]:
    """The ``embeddings`` of an ``/api/embed`` answer, checked: count, size, numbers."""
    if not isinstance(payload, dict):
        raise EmbeddingError("answer is not an object", message_key="search.semantic.failed")
    raw = cast("dict[str, object]", payload).get("embeddings")
    if not isinstance(raw, list):
        raise EmbeddingError("answer has no embeddings", message_key="search.semantic.failed")
    rows = cast("list[object]", raw)
    if len(rows) != expected:
        raise EmbeddingError(
            f"{len(rows)} embeddings for {expected} texts", message_key="search.semantic.failed"
        )
    vectors: list[list[float]] = []
    size = -1
    for row in rows:
        if not isinstance(row, list) or not row:
            raise EmbeddingError("bad embedding", message_key="search.semantic.failed")
        values = cast("list[object]", row)
        if not all(isinstance(v, int | float) and not isinstance(v, bool) for v in values):
            raise EmbeddingError("embedding is not numeric", message_key="search.semantic.failed")
        if size not in (-1, len(values)):
            raise EmbeddingError("embeddings differ in size", message_key="search.semantic.failed")
        size = len(values)
        vectors.append([float(cast("float", v)) for v in values])
    return vectors
