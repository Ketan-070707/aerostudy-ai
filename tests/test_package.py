"""Smoke tests for the package skeleton created in phase 0."""

import importlib
import os
import re
import tomllib
from pathlib import Path

import pytest

import aerostudy

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Sub-packages required by CLAUDE.md, section "Architecture".
EXPECTED_SUBPACKAGES = {
    "app",
    "ui",
    "core",
    "database",
    "documents",
    "rag",
    "ai",
    "mathematics",
    "aeronautics",
    "mechanics",
    "electronics",
    "flashcards",
    "revision",
    "exams",
    "grades",
    "voice",
    "security",
    "integrations",
}


def test_version_matches_pyproject() -> None:
    with (PROJECT_ROOT / "pyproject.toml").open("rb") as f:
        project = tomllib.load(f)["project"]
    assert aerostudy.__version__ == project["version"]
    assert re.fullmatch(r"\d+\.\d+\.\d+(\.dev\d+)?", aerostudy.__version__)


def test_declared_subpackages_match_architecture() -> None:
    assert set(aerostudy.SUBPACKAGES) == EXPECTED_SUBPACKAGES
    assert len(aerostudy.SUBPACKAGES) == len(EXPECTED_SUBPACKAGES)


@pytest.mark.parametrize("name", sorted(EXPECTED_SUBPACKAGES))
def test_subpackage_imports_and_is_documented(name: str) -> None:
    module = importlib.import_module(f"aerostudy.{name}")
    assert module.__doc__, f"aerostudy.{name} needs a docstring"


@pytest.mark.parametrize("name", sorted(EXPECTED_SUBPACKAGES))
def test_tests_mirror_source_tree(name: str) -> None:
    assert (PROJECT_ROOT / "tests" / name).is_dir()


def test_user_data_dir_is_isolated(isolated_data_dir: Path) -> None:
    redirected = Path(os.environ["AEROSTUDY_DATA_DIR"])
    assert redirected == isolated_data_dir
    assert redirected.is_dir()
    appdata = os.environ.get("APPDATA")
    if appdata:
        assert not redirected.is_relative_to(Path(appdata))
