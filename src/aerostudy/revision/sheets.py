"""Extractive, local study sheets. Generated examples use the exact maths engine only."""

import re
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import select

from aerostudy.database.engine import Database
from aerostudy.database.models import RevisionSheet
from aerostudy.mathematics.expressions import ExpressionError
from aerostudy.mathematics.units import GROUPS, UnitError, convert
from aerostudy.mathematics.verification import recompute

KINDS = (
    "short",
    "detail",
    "formulas",
    "definitions",
    "methods",
    "errors",
    "conversions",
    "table",
    "examples",
)
PATTERNS = {
    "formulas": r"=|\$|\\frac|\\\[|≈|≤|≥",
    "definitions": r"\b(définition|definition|est|désigne|appelle|is|means|refers to)\b",
    "methods": r"\b(méthode|method|étape|step|procédure|procedure|calculer|calculate)\b|^\d+[.)]",
    "errors": r"\b(attention|piège|erreurs?|confondre|éviter|mistakes?|errors?|avoid|warning)\b",
}
SI = {u: group[0] for group in GROUPS for u in group[1:]}
QUANTITY = re.compile(r"(?<![\w.,+-])([+-]?\d+(?:[.,]\d+)?(?:[eE][+-]?\d+)?)\s*([^\s,;:()=]+)")


@dataclass(frozen=True)
class Source:
    ref: str
    chapter: str
    text: str


def _examples(line: str) -> list[str]:
    expression = line.split("=", 1)[0].strip().strip("$").strip()
    if not expression or len(expression) > 256:
        return []
    try:
        result = recompute(expression)
    except ExpressionError:
        return []
    if not result.calculation:
        return []
    return [f"{expression} = {result.values[0]}"]


def _conversions(line: str) -> list[str]:
    results: list[str] = []
    for number, symbol in QUANTITY.findall(line):
        symbol = symbol.rstrip(".")
        if symbol in SI:
            try:
                value = convert(float(number.replace(",", ".")), symbol, SI[symbol])
            except UnitError:
                continue
            results.append(f"{number} {symbol} ≈ {value:.10g} {SI[symbol]}")
    return results


def _extract(kind: str, source: Source) -> list[str]:
    lines = [line.strip() for line in source.text.splitlines() if line.strip()]
    if kind in PATTERNS:
        return [line for line in lines if re.search(PATTERNS[kind], line, re.I)]
    if kind == "examples":
        return [result for line in lines for result in _examples(line)]
    if kind == "conversions":
        return [result for line in lines for result in _conversions(line)]
    if kind == "detail":
        return lines
    # Prefer substantive sentences and definitions, retaining their original order.
    sentences = [s for line in lines for s in re.split(r"(?<=[.!?])\s+", line)]
    ranked = sorted(
        range(len(sentences)),
        key=lambda i: (
            bool(re.search(PATTERNS["definitions"], sentences[i], re.I)),
            min(len(sentences[i]), 160),
        ),
        reverse=True,
    )
    return [sentences[i] for i in sorted(ranked[:2])]


def _cell(value: str) -> str:
    return value.replace("\n", " ").replace("|", r"\|")


def compose(
    kind: str,
    sources: list[Source],
    title: str,
    label: str,
    check: Callable[[], None] | None = None,
) -> str:
    if kind not in KINDS:
        raise ValueError(kind)
    parts: list[str] = []
    for source in sources:
        if check:
            check()
        lines = list(dict.fromkeys(_extract(kind, source)))
        if not lines:
            continue
        if kind == "table":
            parts.extend(f"| {_cell(line)} | {_cell(source.ref)} |" for line in lines)
        else:
            parts.append("## " + (source.chapter or source.ref))
            parts.extend(f"- {line}  \n  *{label} · {source.ref}*" for line in lines)
    if not parts:
        return ""
    if kind == "table":
        parts.insert(0, f"| {_cell(title)} | {label} |\n| --- | --- |")
    return "# " + title + "\n\n" + ("\n" if kind == "table" else "\n\n").join(parts)


def outline(text: str) -> list[tuple[int, str]]:
    nodes: list[tuple[int, str]] = []
    stack: list[tuple[int, int]] = []
    for line in text.splitlines():
        match = re.match(r"^(#{1,6})\s+(.+)", line)
        if not match:
            continue
        level = len(match[1])
        while stack and stack[-1][0] >= level:
            stack.pop()
        nodes.append((stack[-1][1] if stack else -1, match[2]))
        stack.append((level, len(nodes) - 1))
    return nodes


class Sheets:
    def __init__(self, db: Database):
        self.db = db

    def listing(self) -> list[tuple[int, str]]:
        with self.db.session() as s:
            return [
                (i, title)
                for i, title in s.execute(
                    select(RevisionSheet.id, RevisionSheet.title).order_by(RevisionSheet.id.desc())
                )
            ]

    def read(self, sheet_id: int) -> str:
        with self.db.session() as s:
            return s.scalars(
                select(RevisionSheet.markdown).where(RevisionSheet.id == sheet_id)
            ).one()

    def save(self, sheet_id: int | None, title: str, text: str) -> int:
        with self.db.session() as s:
            if sheet_id is None:
                sheet = RevisionSheet()
                s.add(sheet)
            else:
                sheet = s.scalars(select(RevisionSheet).where(RevisionSheet.id == sheet_id)).one()
            sheet.title = title
            sheet.markdown = text
            s.flush()
            return sheet.id
