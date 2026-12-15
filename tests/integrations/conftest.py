"""Fixtures for the integration tests: the same migrated database and library as the
document tests."""

from tests.documents.conftest import database, library

__all__ = ["database", "library"]
