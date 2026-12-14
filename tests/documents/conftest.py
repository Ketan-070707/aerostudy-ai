"""Fixtures for the document import tests: a migrated database and a library."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from aerostudy.database.service import DatabaseService
from aerostudy.documents.library import Library

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "tests" / "fixtures" / "corpus"
EDGE = ROOT / "tests" / "fixtures" / "corpus_edge"


@pytest.fixture
def database(isolated_data_dir: Path) -> Iterator[DatabaseService]:
    service = DatabaseService(isolated_data_dir / "aerostudy.db", isolated_data_dir / "backups")
    service.open()
    yield service
    service.close()


@pytest.fixture
def library(database: DatabaseService, isolated_data_dir: Path) -> Library:
    return Library(database.db, isolated_data_dir / "documents")
