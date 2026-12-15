"""Import files into the library: check, copy intact, fingerprint, extract, store.

For each file (docs/SPEC.md §8.3):
1. :func:`checks.check_file` (real type, size, Office archive, macros);
2. copy to ``documents/.incoming/`` while computing SHA-256, so the stored copy is exactly
   the bytes that were fingerprinted; the user's original is only read, never changed;
   the checks run again on this private copy, which is the only one read from now on;
3. same fingerprint already in the library → duplicate, nothing is added;
4. extraction by reference unit, from the copy;
5. the copy is renamed ``documents/<sha256><ext>`` and the document and its units are saved
   in one transaction (if that fails, the copy is removed).

A file with the same name as a document already there but another fingerprint becomes a
new version linked to the previous one. Each file is independent: one failure or a
cancellation never undoes the files already imported.
"""

from __future__ import annotations

import hashlib
import logging
import os
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Final

from sqlalchemy import delete, func, select

from aerostudy.core.errors import AeroStudyError, DocumentRejectedError, TaskCancelledError
from aerostudy.core.tasks import TaskContext, TaskHandle, TaskManager
from aerostudy.database.engine import Database
from aerostudy.database.models import Document, DocumentUnit
from aerostudy.documents.checks import KNOWN_EXTENSIONS, MIB, Limits, check_file
from aerostudy.documents.extract import Extraction, extract

_log = logging.getLogger(__name__)

CHUNK: Final = MIB
INCOMING: Final = ".incoming"
SKIPPED_NAMES: Final = frozenset({"desktop.ini", "thumbs.db", ".ds_store"})


class DocumentStatus(StrEnum):
    READY = "ready"
    NEEDS_OCR = "needs_ocr"  # picture or scan: text expected from OCR (lot 2-B2)


class Outcome(StrEnum):
    IMPORTED = "imported"
    NEW_VERSION = "new_version"
    DUPLICATE = "duplicate"
    REJECTED = "rejected"
    FAILED = "failed"


@dataclass(frozen=True)
class FileResult:
    path: Path
    outcome: Outcome
    document_id: int | None = None
    message_key: str | None = None  # why it was rejected or failed (i18n key)
    params: dict[str, str | int | float] = field(default_factory=dict[str, str | int | float])


@dataclass
class ImportReport:
    """Filled as files are processed, so it stays meaningful after a cancellation."""

    total: int = 0
    results: list[FileResult] = field(default_factory=list[FileResult])
    cancelled: bool = False

    def count(self, outcome: Outcome) -> int:
        return sum(1 for result in self.results if result.outcome is outcome)


@dataclass(frozen=True)
class DocumentInfo:
    id: int
    title: str
    original_name: str
    file_kind: str
    status: str
    version: int
    previous_version_id: int | None
    size_bytes: int
    imported_at: datetime
    sha256: str
    unit_count: int


def collect_files(paths: Iterable[Path]) -> list[Path]:
    """Files to import: those given, plus the known files found in the folders given.

    Folders are walked recursively without following links; hidden files, Office lock files
    (``~$…``) and system files are skipped.
    """
    found: dict[Path, None] = {}
    for path in paths:
        if path.is_dir():
            for root, dirs, names in os.walk(path, followlinks=False):
                dirs[:] = sorted(d for d in dirs if not d.startswith("."))
                for name in sorted(names):
                    lowered = name.lower()
                    if (
                        name.startswith((".", "~$"))
                        or lowered in SKIPPED_NAMES
                        or Path(lowered).suffix not in KNOWN_EXTENSIONS
                    ):
                        continue
                    found[Path(root) / name] = None
        else:
            found[path] = None
    return list(found)


class Library:
    def __init__(
        self,
        db: Database,
        documents_dir: Path,
        limits: Limits | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.db = db
        self.documents_dir = documents_dir
        self.limits = limits or Limits()
        self._now = now
        self._incoming = documents_dir / INCOMING
        self._clean_incoming()

    # ------------------------------------------------------------------ queries

    def stored_path(self, document_id: int) -> Path:
        with self.db.session() as session:
            document = session.get(Document, document_id)
            if document is None:
                raise KeyError(document_id)
            return self.documents_dir / document.stored_name

    def documents(self) -> list[DocumentInfo]:
        with self.db.session() as session:
            counts = (
                select(DocumentUnit.document_id, func.count().label("n"))
                .group_by(DocumentUnit.document_id)
                .subquery()
            )
            rows = session.execute(
                select(Document, func.coalesce(counts.c.n, 0))
                .outerjoin(counts, counts.c.document_id == Document.id)
                .order_by(Document.id)
            ).all()
            return [
                DocumentInfo(
                    id=d.id,
                    title=d.title,
                    original_name=d.original_name,
                    file_kind=d.file_kind,
                    status=d.status,
                    version=d.version,
                    previous_version_id=d.previous_version_id,
                    size_bytes=d.size_bytes,
                    imported_at=d.imported_at,
                    sha256=d.sha256,
                    unit_count=n,
                )
                for d, n in rows
            ]

    def units(self, document_id: int) -> list[tuple[str, str, str]]:
        """``(unit kind, reference, text)`` of a document, in order."""
        with self.db.session() as session:
            rows = session.execute(
                select(DocumentUnit.unit_kind, DocumentUnit.unit_ref, DocumentUnit.text)
                .where(DocumentUnit.document_id == document_id)
                .order_by(DocumentUnit.position)
            ).all()
            return [(kind, ref, text) for kind, ref, text in rows]

    # ------------------------------------------------------------------ changes

    def delete(self, document_id: int) -> None:
        """Remove a document, its units (cascade) and its stored copy."""
        with self.db.session() as session:
            document = session.get(Document, document_id)
            if document is None:
                return
            stored = self.documents_dir / document.stored_name
            session.execute(delete(Document).where(Document.id == document_id))
        stored.unlink(missing_ok=True)
        _log.info("Document %d deleted", document_id)

    def start_import(
        self, tasks: TaskManager, paths: Iterable[Path], title: str
    ) -> tuple[TaskHandle[ImportReport], ImportReport]:
        """Run :meth:`import_files` in the background; the report fills up as it goes."""
        report = ImportReport()
        targets = list(paths)
        handle = tasks.submit(title, lambda ctx: self.import_files(targets, ctx, report))
        return handle, report

    def import_files(
        self,
        paths: Iterable[Path],
        ctx: TaskContext | None = None,
        report: ImportReport | None = None,
    ) -> ImportReport:
        report = report if report is not None else ImportReport()
        files = collect_files(paths)
        report.total = len(files)
        cancelled = (lambda: ctx.cancelled) if ctx is not None else (lambda: False)
        try:
            for index, path in enumerate(files):
                if ctx is not None:
                    ctx.check_cancelled()
                    ctx.report(index / max(1, len(files)), path.name)
                report.results.append(self.import_one(path, cancelled))
        except TaskCancelledError:
            report.cancelled = True
            _log.info("Import cancelled after %d of %d files", len(report.results), len(files))
            raise
        if ctx is not None:
            ctx.report(1.0, "")
        return report

    def import_one(self, path: Path, cancelled: Callable[[], bool] = lambda: False) -> FileResult:
        temporary: Path | None = None
        try:
            check_file(path, self.limits)  # early, cheap refusal before any copy
            temporary, digest, size = self._copy(path)
            # Checked again on the private copy: the bytes checked are the bytes read and
            # stored, even if the original was replaced in between.
            kind = check_file(temporary, self.limits, suffix=path.suffix)
            existing = self._find_by_hash(digest)
            if existing is not None:
                return FileResult(
                    path,
                    Outcome.DUPLICATE,
                    existing[0],
                    "import.duplicate",
                    {"name": path.name, "title": existing[1]},
                )
            extraction = extract(temporary, kind, cancelled)
            stored_name = f"{digest}{path.suffix.lower()}"
            final = self.documents_dir / stored_name
            temporary.replace(final)
            temporary = None
            try:
                document_id, version = self._save(
                    path, kind.value, stored_name, digest, size, extraction
                )
            except BaseException:
                final.unlink(missing_ok=True)
                raise
            outcome = Outcome.NEW_VERSION if version > 1 else Outcome.IMPORTED
            _log.info(
                "Imported document %d (%s, %d units)", document_id, kind, len(extraction.units)
            )
            return FileResult(path, outcome, document_id)
        except DocumentRejectedError as exc:
            _log.info("Rejected %s: %s", path.name, exc.message_key)
            params = {**exc.params, "name": path.name}  # not the temporary copy's name
            return FileResult(path, Outcome.REJECTED, None, exc.message_key, params)
        except TaskCancelledError:
            raise
        except (AeroStudyError, OSError) as exc:
            _log.exception("Import of %s failed", path.name)
            key = exc.message_key if isinstance(exc, AeroStudyError) else "import.failed"
            return FileResult(path, Outcome.FAILED, None, key, {"name": path.name})
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    # ------------------------------------------------------------------ internals

    def _clean_incoming(self) -> None:
        """Remove copies left by an import interrupted by a crash (our own files only)."""
        if self._incoming.is_dir():
            for leftover in self._incoming.glob("*.part"):
                leftover.unlink(missing_ok=True)

    def _copy(self, source: Path) -> tuple[Path, str, int]:
        self._incoming.mkdir(parents=True, exist_ok=True)
        target = self._incoming / f"{uuid.uuid4().hex}.part"
        digest = hashlib.sha256()
        size = 0
        with source.open("rb") as reader, target.open("xb") as writer:
            while chunk := reader.read(CHUNK):
                size += len(chunk)
                if size > self.limits.max_file_bytes:  # the file grew since the check
                    writer.close()
                    target.unlink(missing_ok=True)
                    raise DocumentRejectedError(
                        source.name,
                        message_key="import.rejected.too_large",
                        name=source.name,
                        size_mb=round(size / MIB, 1),
                        max_mb=round(self.limits.max_file_bytes / MIB),
                    )
                digest.update(chunk)
                writer.write(chunk)
        return target, digest.hexdigest(), size

    def _find_by_hash(self, digest: str) -> tuple[int, str] | None:
        with self.db.session() as session:
            row = session.execute(
                select(Document.id, Document.title).where(Document.sha256 == digest)
            ).first()
            return (row[0], row[1]) if row is not None else None

    def _save(
        self,
        path: Path,
        kind: str,
        stored_name: str,
        digest: str,
        size: int,
        extraction: Extraction,
    ) -> tuple[int, int]:
        with self.db.session() as session:
            previous = session.execute(
                select(Document)
                .where(func.lower(Document.original_name) == path.name.lower())
                .order_by(Document.version.desc())
                .limit(1)
            ).scalar_one_or_none()
            document = Document(
                title=path.stem[:300],
                original_name=path.name[:300],
                file_kind=kind,
                stored_name=stored_name,
                sha256=digest,
                size_bytes=size,
                imported_at=self._now(),
                status=(
                    DocumentStatus.NEEDS_OCR if extraction.needs_ocr else DocumentStatus.READY
                ).value,
                version=previous.version + 1 if previous is not None else 1,
                previous_version_id=previous.id if previous is not None else None,
            )
            document.units = [
                DocumentUnit(position=i, unit_kind=u.kind.value, unit_ref=u.ref, text=u.text)
                for i, u in enumerate(extraction.units, start=1)
            ]
            session.add(document)
            session.flush()
            return document.id, document.version
