"""Models suggested in the settings, with what is known before downloading them.

Ollama tells a model's size only once its download has started, so the sizes below were read
on the Ollama registry on 14/12/2026 (ADR-009) and are shown with that date. Nothing here is
downloaded by itself: a download always starts from a confirmed click (CLAUDE.md rule 4).
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

SIZES_CHECKED: Final = "2026-12-14"


@dataclass(frozen=True)
class SuggestedModel:
    name: str
    kind: Literal["chat", "embedding"]
    size_bytes: int  # on the registry, on SIZES_CHECKED
    licence: str  # as the model's own page states it
    note_key: str  # i18n key: why it is suggested
    licence_confirmed: bool = True  # False: not in Ollama's manifest, only on the origin page


SUGGESTED: Final = (
    SuggestedModel("qwen3.5:4b", "chat", 3_300_000_000, "Apache-2.0", "ai.suggest.qwen_chat"),
    SuggestedModel("bge-m3", "embedding", 1_160_000_000, "MIT", "ai.suggest.bge"),
    SuggestedModel(
        "qwen3-embedding:0.6b",
        "embedding",
        640_000_000,
        "Apache-2.0",
        "ai.suggest.qwen_embed",
        licence_confirmed=False,
    ),
    SuggestedModel(
        "granite-embedding:278m", "embedding", 560_000_000, "Apache-2.0", "ai.suggest.granite"
    ),
)


def suggestion(name: str) -> SuggestedModel | None:
    return next((s for s in SUGGESTED if s.name == name), None)


def models_dir() -> Path:
    """Where Ollama keeps its models (``OLLAMA_MODELS``, else its default folder)."""
    configured = os.environ.get("OLLAMA_MODELS", "").strip()
    return Path(configured) if configured else Path.home() / ".ollama" / "models"


def free_space(path: Path | None = None) -> int | None:
    """Free bytes on the drive of ``path`` (the models folder by default)."""
    target = path or models_dir()
    for candidate in (target, *target.parents):
        if candidate.exists():
            try:
                return shutil.disk_usage(candidate).free
            except OSError:
                return None
    return None
