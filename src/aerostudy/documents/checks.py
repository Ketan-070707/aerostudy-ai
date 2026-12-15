"""Safety checks run on every file before it is copied or read (docs/SPEC.md §8.3).

- The real type comes from the first bytes of the file (its signature), never from the
  extension alone, and both must agree: a picture renamed ``.pdf`` is refused.
- Size is bounded, and so is an Office file once unzipped (number of entries and declared
  sizes). ``zipfile`` never returns more bytes than an entry declares, so the declared total
  really bounds what extraction can decompress.
- Files that can carry macros are refused; macros are never run (nothing here runs code).
"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final

from aerostudy.core.errors import DocumentRejectedError

MIB: Final = 1024 * 1024


class FileKind(StrEnum):
    PDF = "pdf"
    DOCX = "docx"
    PPTX = "pptx"
    XLSX = "xlsx"
    TEXT = "text"
    MARKDOWN = "markdown"
    PNG = "png"
    JPEG = "jpeg"


EXTENSIONS: Final[dict[str, FileKind]] = {
    ".pdf": FileKind.PDF,
    ".docx": FileKind.DOCX,
    ".pptx": FileKind.PPTX,
    ".xlsx": FileKind.XLSX,
    ".txt": FileKind.TEXT,
    ".md": FileKind.MARKDOWN,
    ".markdown": FileKind.MARKDOWN,
    ".png": FileKind.PNG,
    ".jpg": FileKind.JPEG,
    ".jpeg": FileKind.JPEG,
}
MACRO_EXTENSIONS: Final = frozenset(
    {".docm", ".dotm", ".pptm", ".potm", ".ppsm", ".xlsm", ".xltm", ".xlam"}
)
LEGACY_EXTENSIONS: Final = frozenset({".doc", ".ppt", ".xls"})
# Extensions worth reporting when a folder is imported (others are skipped silently).
KNOWN_EXTENSIONS: Final = frozenset(EXTENSIONS) | MACRO_EXTENSIONS | LEGACY_EXTENSIONS

OFFICE_MAIN_PART: Final = {
    FileKind.DOCX: "word/document.xml",
    FileKind.PPTX: "ppt/presentation.xml",
    FileKind.XLSX: "xl/workbook.xml",
}
OLE_SIGNATURE: Final = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"  # old Office or encrypted Office
ZIP_SIGNATURE: Final = b"PK\x03\x04"
PNG_SIGNATURE: Final = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURE: Final = b"\xff\xd8\xff"
TEXT_PROBE_BYTES: Final = 64 * 1024


@dataclass(frozen=True)
class Limits:
    """Import bounds (the file size comes from the settings)."""

    max_file_bytes: int = 200 * MIB
    max_unzipped_bytes: int = 512 * MIB
    max_zip_entries: int = 10_000
    # OCR is slow (about 2 s a page): a huge scan is read up to these limits, then marked
    # « partly read » and never retried automatically.
    max_ocr_pages: int = 200
    ocr_budget_s: float = 30 * 60


def _reject(key: str, path: Path, **params: str | int | float) -> DocumentRejectedError:
    return DocumentRejectedError(f"{key}: {path.name}", message_key=key, name=path.name, **params)


def signature_kind(head: bytes) -> str | None:
    """Short name of the format announced by the first bytes, for messages and logs."""
    if b"%PDF-" in head[:1024]:
        return "PDF"
    if head.startswith(PNG_SIGNATURE):
        return "PNG"
    if head.startswith(JPEG_SIGNATURE):
        return "JPEG"
    if head.startswith(ZIP_SIGNATURE):
        return "ZIP"
    if head.startswith(OLE_SIGNATURE):
        return "OLE"
    return None


def check_file(path: Path, limits: Limits | None = None, suffix: str | None = None) -> FileKind:
    """Return the kind of ``path`` if it may be imported, else raise DocumentRejectedError.

    ``suffix`` replaces the extension of ``path`` (to check a temporary copy as the file it
    was copied from).
    """
    limits = limits or Limits()
    suffix = (suffix if suffix is not None else path.suffix).lower()
    if suffix in MACRO_EXTENSIONS:
        raise _reject("import.rejected.macros", path)
    if suffix in LEGACY_EXTENSIONS:
        raise _reject("import.rejected.legacy_office", path)
    kind = EXTENSIONS.get(suffix)
    if kind is None:
        raise _reject("import.rejected.unsupported", path, extension=suffix or "?")
    try:
        size = path.stat().st_size
        with path.open("rb") as stream:
            head = stream.read(TEXT_PROBE_BYTES)
    except OSError as exc:
        raise _reject("import.rejected.unreadable", path) from exc
    if size == 0:
        raise _reject("import.rejected.empty", path)
    if size > limits.max_file_bytes:
        raise _reject(
            "import.rejected.too_large",
            path,
            size_mb=round(size / MIB, 1),
            max_mb=round(limits.max_file_bytes / MIB),
        )
    found = signature_kind(head)
    match kind:
        case FileKind.PDF:
            expected = "PDF"
        case FileKind.PNG:
            expected = "PNG"
        case FileKind.JPEG:
            expected = "JPEG"
        case FileKind.DOCX | FileKind.PPTX | FileKind.XLSX:
            if found == "OLE":  # an Office file protected by a password is stored this way
                raise _reject("import.rejected.encrypted", path)
            expected = "ZIP"
        case FileKind.TEXT | FileKind.MARKDOWN:
            if found is not None or b"\x00" in head:
                raise _reject("import.rejected.type_mismatch", path, extension=suffix)
            return kind
    if found != expected:
        raise _reject("import.rejected.type_mismatch", path, extension=suffix)
    if expected == "ZIP":
        _check_office_archive(path, kind, limits, suffix)
    return kind


def _check_office_archive(path: Path, kind: FileKind, limits: Limits, suffix: str) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > limits.max_zip_entries:
                raise _reject("import.rejected.archive_too_large", path)
            if sum(entry.file_size for entry in entries) > limits.max_unzipped_bytes:
                raise _reject("import.rejected.archive_too_large", path)
            names = {entry.filename for entry in entries}
            if any(name.lower().endswith("vbaproject.bin") for name in names):
                raise _reject("import.rejected.macros", path)
            if OFFICE_MAIN_PART[kind] not in names:
                raise _reject("import.rejected.type_mismatch", path, extension=suffix)
            if "[Content_Types].xml" in names:
                types = archive.read("[Content_Types].xml")[: 1024 * 1024]
                if b"macroenabled" in types.lower():
                    raise _reject("import.rejected.macros", path)
    except (zipfile.BadZipFile, OSError, EOFError) as exc:
        raise _reject("import.rejected.unreadable", path) from exc
