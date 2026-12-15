"""Propose a subject, a type and a chapter for an imported document (docs/SPEC.md §8.3).

Rules only (file name, folder names, first page), no AI. The result is a **proposal**: the
library screen shows it as such until the user validates or changes it.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final


class DocType(StrEnum):
    LECTURE = "lecture"  # CM / cours magistral
    TUTORIAL = "tutorial"  # TD
    LAB = "lab"  # TP
    EXAM = "exam"  # annale, partiel, DS
    SOLUTION = "solution"  # corrigé
    OTHER = "other"


@dataclass(frozen=True)
class Proposal:
    subject: str | None
    doc_type: DocType | None
    chapter: str | None


def _plain(text: str) -> str:
    """Lowercase, accents removed, separators turned into spaces."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    ascii_text = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"[_\-.()\[\]]+", " ", ascii_text)


# Order matters: a « corrigé de TD » is a solution, an « annale corrigée » too.
TYPE_RULES: Final[tuple[tuple[DocType, re.Pattern[str]], ...]] = (
    (DocType.SOLUTION, re.compile(r"\b(corrige[es]?|correction|solutions?)\b")),
    (DocType.EXAM, re.compile(r"\b(annales?|partiels?|examens?|exam|ds|controle|qcm)\b")),
    (DocType.LAB, re.compile(r"\b(tp|travaux pratiques)\s*\d*\b")),
    (DocType.TUTORIAL, re.compile(r"\b(td|travaux diriges|exercices?)\s*\d*\b")),
    (DocType.LECTURE, re.compile(r"\b(cm|cours|lecture|chapitre|chap)\s*\d*\b")),
)

# Subject names shown to the user (French, as in the curriculum), found from keywords.
SUBJECT_RULES: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    ("Résistance des matériaux", re.compile(r"\b(rdm|resistance des materiaux|poutres?)\b")),
    ("Mécanique", re.compile(r"\b(mecanique|statique|cinematique|dynamique|torseurs?)\b")),
    ("Aérodynamique", re.compile(r"\b(aero\w*|portance|trainee|atmosphere standard|isa)\b")),
    ("Électronique", re.compile(r"\b(electronique|electricite|circuits?|transistors?)\b")),
    ("Thermodynamique", re.compile(r"\b(thermo\w*)\b")),
    ("Mathématiques", re.compile(r"\b(maths?|mathematiques|analyse|algebre|probabilites)\b")),
    ("Physique", re.compile(r"\b(physique|optique|ondes)\b")),
    ("Informatique", re.compile(r"\b(informatique|python|algorithmique|programmation)\b")),
    ("Anglais", re.compile(r"\b(anglais|english)\b")),
)

# Folder names that say nothing about the subject.
GENERIC_FOLDERS: Final = frozenset(
    {
        "",
        "cours",
        "documents",
        "downloads",
        "telechargements",
        "desktop",
        "bureau",
        "onedrive",
        "ipsa",
        "s1",
        "s2",
        "s3",
        "s4",
        "semestre 1",
        "semestre 2",
        "aero 1",
        "aero 2",
        "td",
        "tp",
        "cm",
        "annales",
        "corriges",
    }
)

FOLDER_DEPTH: Final = 3  # how many parent folders are read


def _own_folders(folder: Path, home: Path | None) -> tuple[str, ...]:
    """Folder names chosen by the user: below the home folder (never « Users » or the
    account name), and without the drive."""
    if home is not None:
        try:
            return folder.relative_to(home).parts
        except ValueError:
            pass
    return tuple(p for p in folder.parts if p != folder.anchor and p.casefold() != "users")


def propose(
    path: Path,
    chapters: Sequence[str | None],
    first_text: str = "",
    home: Path | None = None,
) -> Proposal:
    """Proposal for a file imported from ``path`` (the original location, not the copy).

    ``chapters`` are the chapters found by the extraction, in order; ``first_text`` is the
    text of the first unit (a title page often names the subject). ``home`` is the user's
    home folder (default: the real one): the folders above it say nothing.
    """
    home = home if home is not None else _home()
    folders = [_plain(part) for part in path.parent.parts[-FOLDER_DEPTH:]]
    name = _plain(path.stem)
    where = " ".join([name, *folders])
    head = _plain(first_text[:400])

    doc_type = next((t for t, rule in TYPE_RULES if rule.search(where)), None)
    if doc_type is None:
        doc_type = next((t for t, rule in TYPE_RULES if rule.search(head)), None)

    subject = next((s for s, rule in SUBJECT_RULES if rule.search(where)), None)
    if subject is None:
        subject = next((s for s, rule in SUBJECT_RULES if rule.search(head)), None)
    if subject is None:
        # The closest folder that is not generic names the subject (« Mécanique/TD3.pdf »).
        for raw in reversed(_own_folders(path.parent, home)[-FOLDER_DEPTH:]):
            plain = _plain(raw).strip()
            if plain not in GENERIC_FOLDERS and not any(r.search(plain) for _, r in TYPE_RULES):
                subject = raw.strip()[:120]
                break

    chapter = next((c for c in chapters if c), None)
    return Proposal(subject, doc_type, chapter[:300] if chapter else None)


def _home() -> Path | None:
    try:
        return Path.home()
    except RuntimeError:  # no home folder can be determined
        return None
