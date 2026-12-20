"""Read bounded local files into a preview without persisting any rows."""

import csv
import json
from dataclasses import dataclass
from datetime import date, datetime
from io import BytesIO, StringIO
from pathlib import Path
from typing import Any, cast
from zipfile import ZipFile

from aerostudy.grades.book import LIMIT, STATES, Entry
from aerostudy.grades.engine import classify, parse_score
from aerostudy.grades.rules import GradeError, Rules

MAX_BYTES = 5_000_000


@dataclass(frozen=True)
class Sheet:
    headers: list[str]
    rows: list[list[str]]


def _cell(value: object) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if value is None:
        return ""
    if (
        not isinstance(value, (str, int, float, date))
        or isinstance(value, bool)
        or len(str(value)) > 500
    ):
        raise GradeError()
    return str(value).strip()


def _excel(data: bytes) -> list[list[str]]:
    from openpyxl import load_workbook  # pyright: ignore[reportMissingTypeStubs,reportUnknownVariableType]

    with ZipFile(BytesIO(data)) as archive:
        if sum(f.file_size for f in archive.infolist()) > 30_000_000:
            raise GradeError(message_key="grades.limit")
    book: Any = load_workbook(BytesIO(data), read_only=True, data_only=False, keep_links=False)
    try:
        sheet: Any = book.worksheets[0]
        if (sheet.max_column or 0) > 64 or (sheet.max_row or 0) > LIMIT + 1:
            raise GradeError(message_key="grades.limit")
        rows: list[list[str]] = []
        for row in sheet.iter_rows(max_col=64, max_row=LIMIT + 2):
            if any(cell.data_type in ("f", "e") for cell in row):
                raise GradeError(message_key="grades.formula")
            values = [_cell(cell.value) for cell in row]
            while values and not values[-1]:
                values.pop()
            rows.append(values)
        return rows
    finally:
        book.close()


def read_sheet(path: Path) -> Sheet:
    try:
        with path.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise GradeError(message_key="grades.limit")
        rows: list[list[str]]
        ext = path.suffix.lower()
        if ext == ".xlsx":
            rows = _excel(data)
        elif ext == ".json":
            raw: Any = json.loads(data.decode("utf-8-sig"))
            if isinstance(raw, dict):
                raw = cast(dict[str, Any], raw)["notes"]
            if not isinstance(raw, list) or not raw or len(cast(list[Any], raw)) > LIMIT:
                raise GradeError()
            items = cast(list[dict[str, Any]], raw)
            if any(type(item) is not dict for item in items):
                raise GradeError()
            keys = list(dict.fromkeys(k for item in items for k in item))
            if len(keys) > 64:
                raise GradeError()
            rows = [keys, *[[_cell(item.get(k)) for k in keys] for item in items]]
        elif ext == ".csv":
            text = data.decode("utf-8-sig")
            delimiter = max((";", ",", "\t"), key=text.splitlines()[0].count)
            rows = []
            for row in csv.reader(StringIO(text), delimiter=delimiter, strict=True):
                if len(row) > 64 or len(rows) > LIMIT:
                    raise GradeError(message_key="grades.limit")
                rows.append([_cell(v) for v in row])
        else:
            raise GradeError()
        headers = rows[0]
        body = [r for r in rows[1:] if any(r)]
        if not headers or not body or len(body) > LIMIT or any(len(r) > len(headers) for r in body):
            raise GradeError()
        return Sheet(headers, body)
    except GradeError:
        raise
    except Exception as exc:
        # External parsers can raise a range of XML, ZIP, decoding and structural errors.
        raise GradeError(message_key="grades.file") from exc


def convert(sheet: Sheet, columns: list[int | None], rules: Rules) -> list[Entry]:
    chosen = [i for i in columns if i is not None]
    if (
        len(columns) != 5
        or columns[0] is None
        or columns[2] is None
        or len(set(chosen)) != len(chosen)
        or any(not 0 <= i < len(sheet.headers) for i in chosen)
    ):
        raise GradeError(message_key="grades.mapping")
    codes = {m.code for u in rules.units for m in u.subjects}
    results: list[Entry] = []
    for line, row in enumerate(sheet.rows, 2):
        label, kind, value, stamp, status = [
            row[i] if i is not None and i < len(row) else "" for i in columns
        ]
        try:
            day = None
            if stamp:
                day = (
                    datetime.strptime(stamp, "%d/%m/%Y").date()
                    if "/" in stamp
                    else date.fromisoformat(stamp)
                )
            state = {
                "": "real",
                "justifiée": "excused",
                "injustifiée": "absent",
                "abs": "absent",
                "non justifiée": "absent",
                "simulation": "future",
            }.get(status.lower(), status.lower())
            if value.lower() in ("abs", "absent", "justifiée", "injustifiée"):
                if not status:
                    state = "excused" if value.lower() == "justifiée" else "absent"
                if state not in STATES[2:]:
                    raise GradeError()
                value = ""
            if kind not in dict(rules.weights):
                inferred = classify(kind or label)
                kind = kind if kind and inferred == "Autre" else inferred
            results.append(
                Entry(
                    label, kind, parse_score(value), day, label if label in codes else None, state
                )
            )
        except (ValueError, GradeError) as exc:
            raise GradeError(message_key="grades.row", row=line) from exc
    return results
