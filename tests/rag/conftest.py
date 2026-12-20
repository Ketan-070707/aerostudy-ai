"""Fixtures for the search tests: a library with the fictional corpus, an index, a fake
embedder (no real Ollama is ever called by the tests)."""

import hashlib
import math
import re
from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest

from aerostudy.ai.embeddings import EmbeddingError
from aerostudy.database.service import DatabaseService
from aerostudy.documents.library import Library
from aerostudy.rag.index import SearchIndex

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "tests" / "fixtures" / "corpus"
DIMENSIONS = 64


class FakeEmbedder:
    """Bag of words hashed into a fixed number of dimensions: texts sharing words are close.
    Deterministic, instant, and it counts its calls."""

    def __init__(self, model: str = "fake-embed:1", fail_after: int | None = None) -> None:
        self._model = model
        self.calls: list[list[str]] = []
        self.fail_after = fail_after

    @property
    def model(self) -> str:
        return self._model

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if self.fail_after is not None and len(self.calls) >= self.fail_after:
            raise EmbeddingError("Ollama stopped", message_key="search.semantic.unavailable")
        self.calls.append(list(texts))
        return [vector(t) for t in texts]


def vector(text: str) -> list[float]:
    values = [0.0] * DIMENSIONS
    for word in re.findall(r"\w+", text.lower()):
        if len(word) > 3:
            digest = hashlib.sha256(word[:6].encode("utf-8")).digest()
            values[digest[0] % DIMENSIONS] += 1.0
    if not any(values):
        values[0] = 1.0
    norm = math.sqrt(sum(v * v for v in values))
    return [v / norm for v in values]


@pytest.fixture
def database(isolated_data_dir: Path) -> Iterator[DatabaseService]:
    service = DatabaseService(isolated_data_dir / "aerostudy.db", isolated_data_dir / "backups")
    service.open()
    yield service
    service.close()


@pytest.fixture
def library(database: DatabaseService, isolated_data_dir: Path) -> Library:
    return Library(database.db, isolated_data_dir / "documents")


@pytest.fixture
def index(database: DatabaseService) -> SearchIndex:
    return SearchIndex(database.db)


@pytest.fixture
def embedder() -> FakeEmbedder:
    return FakeEmbedder()
