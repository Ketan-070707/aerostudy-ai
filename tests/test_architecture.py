"""Dependency rules of docs/ARCHITECTURE.md §3, checked on the real source tree."""

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "aerostudy"

ENGINES = frozenset({"mathematics", "aeronautics", "mechanics", "electronics"})
SERVICES = frozenset(
    {"documents", "rag", "flashcards", "revision", "exams", "grades", "voice", "integrations"}
)
FOUNDATION = frozenset({"core", "database", "security"})
QT_MODULES = frozenset({"PySide6", "shiboken6"})

# Internal packages each layer may import (besides itself). ``None`` = no restriction.
ALLOWED_INTERNAL: dict[str, frozenset[str] | None] = {
    "app": None,
    "ui": None,
    **{name: ENGINES | {"ai"} | FOUNDATION for name in SERVICES},
    # Imports from outside (Moodle…) end in the library (ADR-028).
    "integrations": ENGINES | {"ai", "documents"} | FOUNDATION,
    "ai": FOUNDATION,
    **{name: frozenset({"core"}) for name in ENGINES},
    "core": frozenset(),
    "database": frozenset({"core"}),
    "security": frozenset({"core"}),
}
# Layers that must never import Qt (decision to revisit only through DECISIONS.md).
QT_FORBIDDEN = ENGINES | SERVICES | FOUNDATION | {"ai"}


def imported_modules(source: str) -> set[str]:
    modules: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            modules.add(node.module)
    return modules


def violations(layer: str, source: str) -> list[str]:
    found: list[str] = []
    allowed = ALLOWED_INTERNAL[layer]
    for module in sorted(imported_modules(source)):
        parts = module.split(".")
        if parts[0] in QT_MODULES and layer in QT_FORBIDDEN:
            found.append(f"{layer} imports Qt ({module})")
        if parts[0] == "aerostudy" and len(parts) > 1 and allowed is not None:
            target = parts[1]
            if target != layer and target in ALLOWED_INTERNAL and target not in allowed:
                found.append(f"{layer} imports aerostudy.{target} ({module})")
    return found


def test_every_subpackage_has_a_rule() -> None:
    packages = {p.name for p in SRC.iterdir() if (p / "__init__.py").is_file()}
    assert packages == set(ALLOWED_INTERNAL)


@pytest.mark.parametrize("layer", sorted(ALLOWED_INTERNAL))
def test_layer_respects_dependency_rules(layer: str) -> None:
    problems: list[str] = []
    for path in sorted((SRC / layer).rglob("*.py")):
        for problem in violations(layer, path.read_text(encoding="utf-8")):
            problems.append(f"{path.relative_to(SRC)}: {problem}")
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize(
    ("layer", "source"),
    [
        ("mechanics", "from PySide6.QtWidgets import QWidget"),
        ("aeronautics", "import aerostudy.ai.providers"),
        ("mathematics", "from aerostudy.database import models"),
        ("ai", "from aerostudy.ui import main_window"),
        ("core", "from aerostudy.database import engine"),
        ("rag", "import aerostudy.ui"),
    ],
)
def test_checker_detects_violations(layer: str, source: str) -> None:
    assert violations(layer, source)


@pytest.mark.parametrize(
    ("layer", "source"),
    [
        ("mechanics", "import numpy\nfrom aerostudy.core.errors import AeroStudyError"),
        ("rag", "from aerostudy.ai import providers\nfrom aerostudy.database import x"),
        ("ui", "from PySide6.QtWidgets import QWidget\nimport aerostudy.rag"),
    ],
)
def test_checker_accepts_allowed_imports(layer: str, source: str) -> None:
    assert violations(layer, source) == []
