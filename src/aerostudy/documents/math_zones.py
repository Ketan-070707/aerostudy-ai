"""Find the mathematical zones of an extracted text (docs/SPEC.md §8.3, v1).

v1 only **marks** where formulas are: LaTeX already written in the text (Markdown notes:
``$…$`` with no space just inside, as in Pandoc, ``$$…$$``, ``\\(…\\)``, ``\\[…\\]``) and
lines that look like a printed formula
(an equals sign or a relation, with symbols or single-letter variables). Turning a printed
formula into LaTeX comes later. Nothing here computes or checks a result.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Final


class ZoneKind(StrEnum):
    LATEX = "latex"  # LaTeX written as such in the source
    FORMULA = "formula"  # printed formula recognised by its symbols


@dataclass(frozen=True)
class MathZone:
    start: int  # character offsets in the unit text
    end: int
    kind: ZoneKind


LATEX: Final = re.compile(
    r"\$\$(?P<a>.+?)\$\$|\\\[(?P<b>.+?)\\\]|\\\((?P<c>.+?)\\\)|(?<![\\$])\$(?=\S)(?P<d>[^$\n]+?)(?<=\S)\$(?![$\d])",
    re.DOTALL,
)
RELATION: Final = frozenset("=≈≠≤≥<>∝")
FUNCTIONS: Final = frozenset({"sin", "cos", "tan", "exp", "log", "sqrt", "lim", "max", "min"})
# Short French and English words that never belong to a formula.
SMALL_WORDS: Final = frozenset(
    {
        *("à", "au", "aux", "de", "des", "du", "en", "et", "la", "le", "les"),
        *("ou", "on", "si", "un", "une", "a", "an", "and", "at", "by", "is"),
        *("it", "of", "or", "the", "to"),
    }
)
LONG_WORD: Final = re.compile(r"[A-Za-zÀ-ÿ'\u2019]{4,}")  # \u2019: typographic apostrophe
NUMBER_PUNCT: Final = re.compile(r"\d[.,]\d")

Token = tuple[int, int, str]  # start, end, text


def _is_math_token(token: str) -> bool:
    """A token that can belong to a formula: not an ordinary word."""
    if token.endswith(":"):
        return False
    core = token.strip(".,;!?")
    if not core:
        return False
    if core in SMALL_WORDS:  # lower case only: "A" or "I" may be a point or a current
        return False
    return not (LONG_WORD.fullmatch(core.strip("()[]{}")) and core.lower() not in FUNCTIONS)


def _formula(text: str, run: list[Token]) -> tuple[int, int] | None:
    """Span of a run of math tokens if it holds a relation with something on both sides."""
    relations = [i for i, (_s, _e, t) in enumerate(run) if any(c in RELATION for c in t)]
    if not relations:
        return None
    first, last = relations[0], relations[-1]
    left = first > 0 or not run[first][2].startswith(tuple(RELATION))
    right = last < len(run) - 1 or not run[last][2].rstrip(".,;").endswith(tuple(RELATION))
    if not (left and right):
        return None
    start = run[0][0]
    return start, start + len(text[start : run[-1][1]].rstrip(".,;"))


def find_math_zones(text: str) -> list[MathZone]:
    """Zones in reading order, never overlapping (LaTeX first, then printed formulas)."""
    zones = [MathZone(m.start(), m.end(), ZoneKind.LATEX) for m in LATEX.finditer(text)]
    taken = [(zone.start, zone.end) for zone in zones]
    runs: list[list[Token]] = []
    run: list[Token] = []
    for line in re.finditer(r"[^\n]+", text):
        for match in re.finditer(r"\S+", line.group()):
            token: Token = (line.start() + match.start(), line.start() + match.end(), match.group())
            if not _is_math_token(token[2]):
                runs.append(run)
                run = []
                continue
            run.append(token)
            ends_sentence = token[2].endswith((".", ";", ","))
            if ends_sentence and not NUMBER_PUNCT.search(token[2][-3:] + " "):
                runs.append(run)
                run = []
        runs.append(run)
        run = []
    for candidate in runs:
        span = _formula(text, candidate)
        if span is None or any(span[0] < b and a < span[1] for a, b in taken):
            continue
        zones.append(MathZone(span[0], span[1], ZoneKind.FORMULA))
        taken.append(span)
    return sorted(zones, key=lambda zone: zone.start)
