"""Real state of the local AI (Ollama), for the status badge.

Only ``GET /api/tags`` is called: it lists the installed models without loading any of them,
so checking never uses RAM nor disturbs a model loaded by another application (Noor).
"""

from __future__ import annotations

import json
import logging
import urllib.request
from dataclasses import dataclass
from enum import StrEnum
from typing import Final, cast
from urllib.parse import urlsplit

_log = logging.getLogger(__name__)

DEFAULT_OLLAMA_URL: Final = "http://127.0.0.1:11434"
CHECK_TIMEOUT_S: Final = 2.0


class AiState(StrEnum):
    CHECKING = "checking"
    ACTIVE = "active"  # Ollama answers and the configured (or at least one) model exists
    NO_MODEL = "no_model"  # Ollama answers but has no model installed
    MODEL_MISSING = "model_missing"  # the model chosen in the settings is not installed
    UNAVAILABLE = "unavailable"  # Ollama does not answer


@dataclass(frozen=True)
class AiStatus:
    state: AiState
    models: tuple[str, ...] = ()
    model: str = ""  # configured model, if any
    detail: str = ""  # technical detail for the log / diagnostics, never shown as is


def parse_tags(payload: object) -> tuple[str, ...]:
    """Model names from an ``/api/tags`` answer; malformed entries are ignored."""
    if not isinstance(payload, dict):
        raise ValueError("unexpected /api/tags answer")
    models = cast(dict[str, object], payload).get("models", [])
    if not isinstance(models, list):
        raise ValueError("unexpected /api/tags answer")
    names: list[str] = []
    for entry in cast(list[object], models):
        if isinstance(entry, dict):
            name = cast(dict[str, object], entry).get("name")
            if isinstance(name, str) and name:
                names.append(name)
    return tuple(sorted(names))


def classify(models: tuple[str, ...], configured_model: str) -> AiStatus:
    if not models:
        return AiStatus(AiState.NO_MODEL, models, configured_model)
    if configured_model and not _installed(configured_model, models):
        return AiStatus(AiState.MODEL_MISSING, models, configured_model)
    return AiStatus(AiState.ACTIVE, models, configured_model)


def _installed(model: str, models: tuple[str, ...]) -> bool:
    # "qwen3" in the settings means "qwen3:latest" for Ollama.
    candidates = {model, f"{model}:latest"} if ":" not in model else {model}
    return any(name in candidates for name in models)


def check_ollama(
    base_url: str = DEFAULT_OLLAMA_URL,
    configured_model: str = "",
    timeout: float = CHECK_TIMEOUT_S,
) -> AiStatus:
    """Ask Ollama which models are installed. Never raises: failures mean UNAVAILABLE."""
    parts = urlsplit(base_url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return AiStatus(AiState.UNAVAILABLE, model=configured_model, detail="invalid URL")
    url = base_url.rstrip("/") + "/api/tags"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:  # scheme checked above
            payload: object = json.loads(response.read().decode("utf-8"))
        models = parse_tags(payload)
    except (OSError, ValueError) as exc:  # URLError and timeouts are OSError
        _log.debug("Ollama not reachable at %s: %s", base_url, exc)
        return AiStatus(AiState.UNAVAILABLE, model=configured_model, detail=str(exc))
    return classify(models, configured_model)
