"""Portable text and editable Word exports. Never replace an existing file."""

import re
from io import BytesIO
from pathlib import Path

from aerostudy.core.errors import AeroStudyError


class ExportError(AeroStudyError):
    default_message_key = "sheets.export_error"


def write_new(path: Path, data: bytes) -> None:
    if not data:
        raise ExportError()
    try:
        with path.open("xb") as file:
            file.write(data)
    except FileExistsError as exc:
        raise ExportError(message_key="sheets.exists") from exc
    except OSError as exc:
        raise ExportError() from exc


def _cells(text: str) -> list[str]:
    return [cell.strip().replace(r"\|", "|") for cell in re.split(r"(?<!\\)\|", text.strip()[1:-1])]


def word_bytes(text: str) -> bytes:
    """Preserve LaTeX as editable source, including its delimiters."""
    from docx import Document
    from docx.shared import Pt

    doc = Document()
    doc.sections[0].header.paragraphs[0].text = "AEROSTUDY"
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        index += 1
        if not line:
            continue
        if (
            line.startswith("|")
            and line.endswith("|")
            and index < len(lines)
            and re.fullmatch(r"\|(?:\s*:?-{3,}:?\s*\|)+", lines[index].strip())
        ):
            columns = _cells(line)
            table = doc.add_table(rows=0, cols=len(columns))
            table.style = "Light Shading Accent 1"
            index += 1
            while True:
                cells = table.add_row().cells
                for cell, content in zip(cells, columns, strict=True):
                    cell.text = content
                if index >= len(lines):
                    break
                next_line = lines[index].strip()
                if not next_line.startswith("|") or not next_line.endswith("|"):
                    break
                columns = _cells(next_line)
                if len(columns) != len(cells):
                    break
                index += 1
            continue
        heading = re.match(r"^(#{1,6})\s+(.+)", line)
        if heading:
            doc.add_heading(heading[2], level=len(heading[1]))
        elif line.startswith(("- ", "* ")):
            doc.add_paragraph(line[2:], "List Bullet")
        elif line.startswith("> "):
            doc.add_paragraph(line[2:], "Quote")
        elif line.startswith("*") and line.endswith("*"):
            doc.add_paragraph().add_run(line.strip("*")).italic = True
        else:
            run = doc.add_paragraph().add_run(line)
            if line.startswith("$$"):
                run.font.name = "Cambria Math"
                run.font.size = Pt(13)
    stream = BytesIO()
    doc.save(stream)
    return stream.getvalue()
