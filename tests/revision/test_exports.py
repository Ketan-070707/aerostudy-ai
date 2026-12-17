from io import BytesIO
from pathlib import Path

import pytest
from docx import Document

from aerostudy.revision.exports import ExportError, word_bytes, write_new

TEXT = """# Essai

## Définition

- Une force

$$F=m a$$

> Important

| Terme | Unité |
| --- | --- |
| Force | N |

*Source · CM · Page 2*
"""


def test_word() -> None:
    doc = Document(BytesIO(word_bytes(TEXT)))
    assert doc.paragraphs[0].text == "Essai"
    assert doc.tables[0].cell(1, 1).text == "N"
    assert any("F=m a" in p.text for p in doc.paragraphs)
    assert any("Page 2" in p.text for p in doc.paragraphs)


def test_safe(tmp_path: Path) -> None:
    path = tmp_path / "a.md"
    write_new(path, TEXT.encode())
    with pytest.raises(ExportError):
        write_new(path, b"other")
    assert path.read_text(encoding="utf-8") == TEXT
    with pytest.raises(ExportError):
        write_new(tmp_path / "none" / "b.md", b"other")
