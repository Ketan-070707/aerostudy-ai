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

Pictures and scanned PDFs are read by OCR when Tesseract is installed (each unit keeps its
confidence); otherwise they stay « to OCR » and :meth:`Library.run_pending_ocr` reads them
later. Every unit also keeps its chapter, its tables and the position of its formulas.

Files waiting to be imported are written in the ``import_queue`` table: what is left there
when the application closes is imported again at the next start (:meth:`Library.resume`).

A file with the same name as a document already there but another fingerprint becomes a
new version linked to the previous one. Each file is independent: one failure or a
cancellation never undoes the files already imported.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import logging
import os
import re
import shutil
import stat
import time
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from enum import StrEnum
from pathlib import Path
from typing import Final

from sqlalchemy import delete, func, select

from aerostudy.core.errors import AeroStudyError, DocumentRejectedError, TaskCancelledError
from aerostudy.core.tasks import TaskContext, TaskHandle, TaskManager
from aerostudy.database.engine import Database
from aerostudy.database.models import Document, DocumentUnit, ImportQueueItem, PdfAnnotation
from aerostudy.documents.checks import KNOWN_EXTENSIONS, MIB, Limits, check_file
from aerostudy.documents.classify import Proposal, propose
from aerostudy.documents.extract import Table, Unit, UnitKind, extract, heading_of
from aerostudy.documents.math_zones import find_math_zones
from aerostudy.documents.ocr import OcrError, OcrReader, downscale_for_ocr, render_pdf_page
from aerostudy.documents.preview import Rect, Selection

_log = logging.getLogger(__name__)

CHUNK: Final = MIB
INCOMING: Final = ".incoming"
OPENED: Final = ".opened"  # read-only copies opened in other applications
MAX_QUOTE: Final = 4000  # characters kept of a highlighted passage
MAX_NOTE: Final = 10_000  # characters of a note
MAX_OCR_ATTEMPTS: Final = 2  # deferred OCR tries before a document is left alone
SKIPPED_NAMES: Final = frozenset({"desktop.ini", "thumbs.db", ".ds_store"})


class DocumentStatus(StrEnum):
    READY = "ready"
    NEEDS_OCR = "needs_ocr"  # picture or scan: text expected from OCR (lot 2-B2)
    # OCR stopped by the page or time limit: never retried automatically (Limits).
    OCR_PARTIAL = "ocr_partial"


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
    subject: str | None = None
    doc_type: str | None = None  # DocType value
    chapter: str | None = None
    doc_date: date | None = None
    favorite: bool = False
    metadata_confirmed: bool = False


@dataclass(frozen=True)
class Metadata:
    """What the user can edit about a document (library screen)."""

    title: str
    subject: str | None
    doc_type: str | None
    chapter: str | None
    doc_date: date | None
    favorite: bool


@dataclass(frozen=True)
class UnitInfo:
    kind: str
    ref: str
    text: str
    chapter: str | None
    source: str  # "text" or "ocr"
    ocr_confidence: float | None
    math_zones: list[tuple[int, int, str]]
    tables: list[Table]


@dataclass(frozen=True)
class _Content:
    """A unit ready to be stored (after OCR if any)."""

    unit: Unit
    source: str = "text"
    confidence: float | None = None


OcrFinder = Callable[[], OcrReader | None]


@dataclass(frozen=True)
class AnnotationInfo:
    id: int
    document_id: int
    page: int  # from 0
    rects: tuple[Rect, ...]
    quote: str
    note: str
    created_at: datetime


def _annotation_info(row: PdfAnnotation) -> AnnotationInfo:
    rects = tuple(
        (float(r[0]), float(r[1]), float(r[2]), float(r[3])) for r in json.loads(row.rects)
    )
    return AnnotationInfo(
        row.id, row.document_id, row.page, rects, row.quote, row.note, row.created_at
    )


def _clean(value: str | None, limit: int) -> str | None:
    value = (value or "").strip()
    return value[:limit] or None


def _safe_name(title: str) -> str:
    """A file name from a title: letters, digits, spaces and a few safe signs only (no path
    separator, no character Windows forbids, no trailing dot)."""
    name = re.sub(r"[^\w\s\-.()\[\]']+", "_", title).strip(" .")
    return name[:80] or "document"


def _no_ocr() -> OcrReader | None:
    return None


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
        ocr: OcrFinder = _no_ocr,
    ) -> None:
        """``ocr`` finds the OCR engine when first needed (``ocr.find_engine`` in the app)."""
        self.db = db
        self.documents_dir = documents_dir
        self.limits = limits or Limits()
        self._now = now
        self._ocr_finder = ocr
        self._closing = False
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
                    subject=d.subject,
                    doc_type=d.doc_type,
                    chapter=d.chapter,
                    doc_date=d.doc_date,
                    favorite=d.favorite,
                    metadata_confirmed=d.metadata_confirmed,
                )
                for d, n in rows
            ]

    def document(self, document_id: int) -> DocumentInfo | None:
        return next((d for d in self.documents() if d.id == document_id), None)

    def recent(self, limit: int = 5) -> list[DocumentInfo]:
        """Last imported documents first."""
        documents = sorted(self.documents(), key=lambda d: (d.imported_at, d.id), reverse=True)
        return documents[:limit]

    def versions(self, document_id: int) -> list[DocumentInfo]:
        """Every version of a document (same file name), newest first."""
        current = self.document(document_id)
        if current is None:
            return []
        name = current.original_name.lower()
        same = [d for d in self.documents() if d.original_name.lower() == name]
        return sorted(same, key=lambda d: d.version, reverse=True)

    def update_metadata(self, document_id: int, metadata: Metadata) -> None:
        """Save what the user entered; the proposal is then considered validated."""
        title = metadata.title.strip()[:300]
        if not title:
            raise ValueError("a document needs a title")
        with self.db.session() as session:
            document = session.get(Document, document_id)
            if document is None:
                raise KeyError(document_id)
            document.title = title
            document.subject = _clean(metadata.subject, 120)
            document.doc_type = metadata.doc_type or None
            document.chapter = _clean(metadata.chapter, 300)
            document.doc_date = metadata.doc_date
            document.favorite = metadata.favorite
            document.metadata_confirmed = True

    def set_favorite(self, document_id: int, favorite: bool) -> None:
        with self.db.session() as session:
            document = session.get(Document, document_id)
            if document is not None:
                document.favorite = favorite

    # ------------------------------------------------------------------ annotations

    def annotations(self, document_id: int) -> list[AnnotationInfo]:
        """The highlighted passages of a document, by page then position."""
        with self.db.session() as session:
            rows = session.execute(
                select(PdfAnnotation).where(PdfAnnotation.document_id == document_id)
            ).scalars()
            found = [_annotation_info(a) for a in rows]
        return sorted(found, key=lambda a: (a.page, a.rects[0][1] if a.rects else 0, a.id))

    def add_annotation(
        self, document_id: int, page: int, selection: Selection, note: str = ""
    ) -> int:
        """Highlight a passage (in the database: the PDF itself is never changed)."""
        if not selection.rects:
            raise ValueError("an annotation needs at least one rectangle")
        now = self._now()
        with self.db.session() as session:
            document = session.get(Document, document_id)
            if document is None:
                raise KeyError(document_id)
            if document.file_kind != "pdf":
                raise ValueError("only PDF pages can be annotated")
            annotation = PdfAnnotation(
                document_id=document_id,
                page=page,
                rects=json.dumps([list(r) for r in selection.rects]),
                quote=selection.quote[:MAX_QUOTE],
                note=note.strip()[:MAX_NOTE],
                created_at=now,
                updated_at=now,
            )
            session.add(annotation)
            session.flush()
            return annotation.id

    def update_annotation_note(self, annotation_id: int, note: str) -> None:
        with self.db.session() as session:
            annotation = session.get(PdfAnnotation, annotation_id)
            if annotation is None:
                raise KeyError(annotation_id)
            annotation.note = note.strip()[:MAX_NOTE]
            annotation.updated_at = self._now()

    def delete_annotation(self, annotation_id: int) -> None:
        with self.db.session() as session:
            session.execute(delete(PdfAnnotation).where(PdfAnnotation.id == annotation_id))

    def copy_for_opening(self, document_id: int) -> Path:
        """A read-only copy of the original, for « open in the default application »: the
        other application can never change the stored original."""
        with self.db.session() as session:
            document = session.get(Document, document_id)
            if document is None:
                raise KeyError(document_id)
            stored = self.documents_dir / document.stored_name
            name = _safe_name(document.title) + Path(document.stored_name).suffix
        folder = self.documents_dir / OPENED / f"{document_id}"
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / name
        if target.exists():
            target.chmod(stat.S_IWRITE | stat.S_IREAD)
            target.unlink()
        shutil.copyfile(stored, target)
        target.chmod(stat.S_IREAD)
        return target

    def units(self, document_id: int) -> list[UnitInfo]:
        """The units of a document, in order."""
        with self.db.session() as session:
            rows = session.execute(
                select(DocumentUnit)
                .where(DocumentUnit.document_id == document_id)
                .order_by(DocumentUnit.position)
            ).scalars()
            return [
                UnitInfo(
                    kind=u.unit_kind,
                    ref=u.unit_ref,
                    text=u.text,
                    chapter=u.chapter,
                    source=u.source,
                    ocr_confidence=u.ocr_confidence,
                    math_zones=[(a, b, k) for a, b, k in json.loads(u.math_zones or "[]")],
                    tables=[
                        tuple(tuple(row) for row in table) for table in json.loads(u.tables or "[]")
                    ],
                )
                for u in rows
            ]

    def pending_imports(self) -> list[Path]:
        """Files queued by an import that the closing of the application interrupted."""
        with self.db.session() as session:
            paths = session.execute(select(ImportQueueItem.path).order_by(ImportQueueItem.id))
            return [Path(path) for path in paths.scalars()]

    def pending_ocr(self) -> list[int]:
        """Documents still waiting for OCR (Tesseract was missing or failed), except those
        already tried MAX_OCR_ATTEMPTS times (one of them may crash the OCR every time)."""
        with self.db.session() as session:
            ids = session.execute(
                select(Document.id)
                .where(Document.status == DocumentStatus.NEEDS_OCR.value)
                .where(Document.ocr_attempts < MAX_OCR_ATTEMPTS)
                .order_by(Document.id)
            )
            return list(ids.scalars())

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
        self._remove_opened(document_id)
        _log.info("Document %d deleted", document_id)

    def _remove_opened(self, document_id: int) -> None:
        """Remove the read-only copies made for opening this document (if not in use)."""
        folder = self.documents_dir / OPENED / str(document_id)
        if not folder.is_dir():
            return
        for copy in folder.iterdir():
            try:
                copy.chmod(stat.S_IWRITE | stat.S_IREAD)
                copy.unlink()
            except OSError as exc:  # still open in another application: left for later
                _log.info("Opened copy of document %d kept: %s", document_id, exc)
        with contextlib.suppress(OSError):
            folder.rmdir()

    def close(self) -> None:
        """Called when the application closes, before its tasks are cancelled: the files
        still queued then are kept for :meth:`resume` (a cancel by the user drops them)."""
        self._closing = True

    def start_import(
        self, tasks: TaskManager, paths: Iterable[Path], title: str
    ) -> tuple[TaskHandle[ImportReport], ImportReport]:
        """Run :meth:`import_files` in the background; the report fills up as it goes."""
        report = ImportReport()
        files = collect_files(paths)
        self._enqueue(files)
        handle = tasks.submit(title, lambda ctx: self._import_queued(files, ctx, report))
        return handle, report

    def resume(
        self, tasks: TaskManager, title: str
    ) -> tuple[TaskHandle[ImportReport], ImportReport] | None:
        """Import again what an interrupted import left in the queue. ``None`` when nothing
        is waiting.

        Files deleted since are dropped. A file that was being imported when the application
        stopped abnormally is **not** retried (it may be what made it stop): it appears in
        the report as failed (``import.interrupted``), so the user can decide.
        """
        with self.db.session() as session:
            items = session.execute(
                select(ImportQueueItem.path, ImportQueueItem.started).order_by(ImportQueueItem.id)
            ).all()
        self._clear_queue()
        suspects = [Path(path) for path, started in items if started]
        files = [Path(path) for path, started in items if not started and Path(path).is_file()]
        if not files and not suspects:
            return None
        for suspect in suspects:
            _log.warning(
                "Not retried (the application stopped while importing it): %s", suspect.name
            )
        _log.info("Resuming an interrupted import: %d files", len(files))
        handle, report = self.start_import(tasks, files, title)
        report.results.extend(
            FileResult(path, Outcome.FAILED, None, "import.interrupted", {"name": path.name})
            for path in suspects
        )
        return handle, report

    def import_files(
        self,
        paths: Iterable[Path],
        ctx: TaskContext | None = None,
        report: ImportReport | None = None,
    ) -> ImportReport:
        """Import in the calling thread (the interface uses :meth:`start_import`)."""
        files = collect_files(paths)
        self._enqueue(files)
        return self._import_queued(files, ctx, report if report is not None else ImportReport())

    def _import_queued(
        self, files: list[Path], ctx: TaskContext | None, report: ImportReport
    ) -> ImportReport:
        report.total = len(files)
        cancelled = (lambda: ctx.cancelled) if ctx is not None else (lambda: False)
        try:
            for index, path in enumerate(files):
                if ctx is not None:
                    ctx.check_cancelled()
                    ctx.report(index / max(1, len(files)), path.name)
                item = self._mark_started(path)
                try:
                    report.results.append(self.import_one(path, cancelled))
                except TaskCancelledError:
                    self._mark_started(path, item, started=0)  # stopped on purpose
                    raise
                self._dequeue(item)
        except TaskCancelledError:
            report.cancelled = True
            if not self._closing:  # cancelled by the user: forget the rest
                self._clear_queue()
            _log.info("Import cancelled after %d of %d files", len(report.results), len(files))
            raise
        if ctx is not None:
            ctx.report(1.0, "")
        return report

    def start_pending_ocr(self, tasks: TaskManager, title: str) -> TaskHandle[int]:
        return tasks.submit(title, self.run_pending_ocr)

    def run_pending_ocr(self, ctx: TaskContext | None = None) -> int:
        """Read the documents still waiting for OCR; returns how many now have text."""
        engine = self._ocr_finder()
        pending = self.pending_ocr()
        if engine is None or not pending:
            return 0
        cancelled = (lambda: ctx.cancelled) if ctx is not None else (lambda: False)
        done = 0
        for index, document_id in enumerate(pending):
            if ctx is not None:
                ctx.check_cancelled()
                ctx.report(index / len(pending), "")
            with self.db.session() as session:
                document = session.get(Document, document_id)
                if document is None:
                    continue
                # Counted before the OCR, so a crash in it still counts (no endless retry).
                document.ocr_attempts += 1
                stored = self.documents_dir / document.stored_name
                kind = document.file_kind
                units = [
                    Unit(UnitKind(u.unit_kind), u.unit_ref, u.text, u.chapter)
                    for u in document.units
                ]
            try:
                read = self._ocr(engine, stored, kind, units, cancelled)
            except TaskCancelledError:
                self._uncount_ocr(document_id)  # stopped on purpose: not a failed try
                raise
            if read is None:
                continue
            contents, complete = read
            with self.db.session() as session:
                document = session.get(Document, document_id)
                if document is None:
                    continue
                # Old units first: the new ones reuse their positions.
                session.execute(delete(DocumentUnit).where(DocumentUnit.document_id == document_id))
                session.expire(document, ["units"])
                document.units = self._unit_rows(contents)
                status = DocumentStatus.READY if complete else DocumentStatus.OCR_PARTIAL
                document.status = status.value
            done += 1
        return done

    def _uncount_ocr(self, document_id: int) -> None:
        with self.db.session() as session:
            document = session.get(Document, document_id)
            if document is not None and document.ocr_attempts > 0:
                document.ocr_attempts -= 1

    def import_one(self, path: Path, cancelled: Callable[[], bool] = lambda: False) -> FileResult:
        temporary: Path | None = None
        try:
            check_file(path, self.limits)  # early, cheap refusal before any copy
            known = self._find_by_hash(self._hash(path))
            if known is not None:  # already there: no copy needed (fast re-import)
                return self._duplicate(path, known)
            temporary, digest, size = self._copy(path)
            # Checked again on the private copy: the bytes checked are the bytes read and
            # stored, even if the original was replaced in between.
            kind = check_file(temporary, self.limits, suffix=path.suffix)
            existing = self._find_by_hash(digest)
            if existing is not None:
                return self._duplicate(path, existing)
            extraction = extract(temporary, kind, cancelled)
            contents = [_Content(unit) for unit in extraction.units]
            needs_ocr = extraction.needs_ocr
            partial = False
            if needs_ocr:
                engine = self._ocr_finder()
                read = (
                    self._ocr(engine, temporary, kind.value, list(extraction.units), cancelled)
                    if engine is not None
                    else None
                )
                if read is not None:
                    contents, needs_ocr = read[0], False
                    partial = not read[1]
            stored_name = f"{digest}{path.suffix.lower()}"
            final = self.documents_dir / stored_name
            temporary.replace(final)
            temporary = None
            try:
                if needs_ocr:
                    status = DocumentStatus.NEEDS_OCR
                elif partial:
                    status = DocumentStatus.OCR_PARTIAL
                else:
                    status = DocumentStatus.READY
                proposal = propose(
                    path,
                    [c.unit.chapter for c in contents],
                    contents[0].unit.text if contents else "",
                )
                document_id, version = self._save(
                    path, kind.value, stored_name, digest, size, contents, status, proposal
                )
            except BaseException:
                final.unlink(missing_ok=True)
                raise
            outcome = Outcome.NEW_VERSION if version > 1 else Outcome.IMPORTED
            _log.info("Imported document %d (%s, %d units)", document_id, kind, len(contents))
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

    def _duplicate(self, path: Path, existing: tuple[int, str]) -> FileResult:
        return FileResult(
            path,
            Outcome.DUPLICATE,
            existing[0],
            "import.duplicate",
            {"name": path.name, "title": existing[1]},
        )

    def _ocr(
        self,
        engine: OcrReader,
        file: Path,
        kind: str,
        units: list[Unit],
        cancelled: Callable[[], bool],
    ) -> tuple[list[_Content], bool] | None:
        """OCR each unit (PDF page rendered as an image, or the picture itself).

        Returns the units and ``True`` if everything was read, ``False`` if the page count
        or time budget stopped it (the rest keeps its empty text); ``None`` if Tesseract
        fails (the document then stays « to OCR »).
        """
        self._incoming.mkdir(parents=True, exist_ok=True)
        contents: list[_Content] = []
        chapter: str | None = None
        deadline = time.monotonic() + self.limits.ocr_budget_s
        complete = True
        try:
            for index, unit in enumerate(units):
                if index >= self.limits.max_ocr_pages or time.monotonic() > deadline:
                    _log.warning("OCR of %s stopped after %d pages (limits)", file.name, index)
                    complete = False
                    contents.extend(_Content(rest) for rest in units[index:])
                    break
                image = self._incoming / f"{uuid.uuid4().hex}.part"
                try:
                    if kind == "pdf":
                        render_pdf_page(file, index, image)
                    else:
                        downscale_for_ocr(file, image)
                    result = engine.read(image, cancelled)
                finally:
                    image.unlink(missing_ok=True)
                chapter = heading_of(result.text) or chapter
                read = Unit(unit.kind, unit.ref, result.text, unit.chapter or chapter, unit.tables)
                contents.append(_Content(read, "ocr", result.confidence))
        except (OcrError, OSError) as exc:
            _log.warning("OCR failed on %s: %s", file.name, exc)
            return None
        return contents, complete

    def _hash(self, path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as reader:
            while chunk := reader.read(CHUNK):
                digest.update(chunk)
        return digest.hexdigest()

    def _enqueue(self, files: list[Path]) -> None:
        with self.db.session() as session:
            now = self._now()
            session.add_all(ImportQueueItem(path=str(path), added_at=now) for path in files)

    def _mark_started(self, path: Path, item: int | None = None, started: int = 1) -> int | None:
        """Flag the queue entry of ``path`` (the first not yet started, or ``item``)."""
        with self.db.session() as session:
            if item is None:
                item = session.execute(
                    select(ImportQueueItem.id)
                    .where(ImportQueueItem.path == str(path), ImportQueueItem.started == 0)
                    .order_by(ImportQueueItem.id)
                    .limit(1)
                ).scalar_one_or_none()
            if item is not None:
                entry = session.get(ImportQueueItem, item)
                if entry is not None:
                    entry.started = started
            return item

    def _dequeue(self, item: int | None) -> None:
        if item is None:
            return
        with self.db.session() as session:
            session.execute(delete(ImportQueueItem).where(ImportQueueItem.id == item))

    def _clear_queue(self) -> None:
        with self.db.session() as session:
            session.execute(delete(ImportQueueItem))

    @staticmethod
    def _unit_rows(contents: list[_Content]) -> list[DocumentUnit]:
        rows: list[DocumentUnit] = []
        for position, content in enumerate(contents, start=1):
            unit = content.unit
            zones = [[z.start, z.end, z.kind.value] for z in find_math_zones(unit.text)]
            rows.append(
                DocumentUnit(
                    position=position,
                    unit_kind=unit.kind.value,
                    unit_ref=unit.ref,
                    text=unit.text,
                    source=content.source,
                    ocr_confidence=content.confidence,
                    chapter=unit.chapter,
                    math_zones=json.dumps(zones) if zones else None,
                    tables=json.dumps(unit.tables, ensure_ascii=False) if unit.tables else None,
                )
            )
        return rows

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
        contents: list[_Content],
        status: DocumentStatus,
        proposal: Proposal,
    ) -> tuple[int, int]:
        with self.db.session() as session:
            previous = session.execute(
                select(Document)
                .where(func.lower(Document.original_name) == path.name.lower())
                .order_by(Document.version.desc())
                .limit(1)
            ).scalar_one_or_none()
            if previous is not None and previous.metadata_confirmed:
                # A new version keeps what the user chose for the previous one.
                title, subject, doc_type = previous.title, previous.subject, previous.doc_type
                chapter, favorite, confirmed = previous.chapter, previous.favorite, True
            else:
                title, subject = path.stem[:300], proposal.subject
                doc_type = proposal.doc_type.value if proposal.doc_type else None
                chapter, favorite, confirmed = proposal.chapter, False, False
            document = Document(
                title=title,
                subject=subject,
                doc_type=doc_type,
                chapter=chapter,
                favorite=favorite,
                metadata_confirmed=confirmed,
                original_name=path.name[:300],
                file_kind=kind,
                stored_name=stored_name,
                sha256=digest,
                size_bytes=size,
                imported_at=self._now(),
                status=status.value,
                version=previous.version + 1 if previous is not None else 1,
                previous_version_id=previous.id if previous is not None else None,
            )
            document.units = self._unit_rows(contents)
            session.add(document)
            session.flush()
            return document.id, document.version
