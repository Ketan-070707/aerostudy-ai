"""Library screen (docs/SPEC.md §8.3, phase 2 lot C).

Import (buttons, drag and drop of files and folders) in the background with a visible,
cancellable progress; list or grid; filters (subject, type, chapter, favourites) and a
search on the metadata; preview (PDF pages, pictures, text, Markdown, extracted text of
Office files); editable metadata with the automatic classification shown as a proposal;
versions; deletion.

Not here yet (TASKS.md): full-text search (lot D) and PDF annotations (lot C2).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from PySide6.QtCore import (
    QAbstractListModel,
    QDate,
    QModelIndex,
    QPersistentModelIndex,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QDragEnterEvent,
    QDropEvent,
    QFontMetrics,
    QIcon,
    QImageReader,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPixmap,
    QResizeEvent,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from aerostudy.app.bootstrap import import_limits
from aerostudy.core.config import Settings
from aerostudy.core.tasks import FINAL_STATES, TaskFinished, TaskHandle, TaskState
from aerostudy.documents.classify import DocType
from aerostudy.documents.library import (
    AnnotationInfo,
    DocumentInfo,
    DocumentStatus,
    ImportReport,
    Metadata,
    Outcome,
    UnitInfo,
)
from aerostudy.documents.ocr import LOW_CONFIDENCE
from aerostudy.documents.preview import Rect, pdf_page_count, render_pdf_page_png, select_text
from aerostudy.integrations.moodle import Course, MoodleClient, MoodleState, synchronise
from aerostudy.rag.index import SearchHit, SearchResults
from aerostudy.ui.components import (
    Card,
    EmptyState,
    ProgressBar,
    form_row,
    plain_label,
    plain_tip,
    primary_button,
    secondary_button,
    set_tone,
    text_field,
)
from aerostudy.ui.moodle_dialog import MoodleDialog, ask_courses
from aerostudy.ui.search_controller import TEXT_TASKS
from aerostudy.ui.theme import Tokens, make_icon

if TYPE_CHECKING:
    from aerostudy.ui.context import UiContext

_log = logging.getLogger(__name__)

ID_ROLE: Final = Qt.ItemDataRole.UserRole + 1
POLL_MS: Final = 150
PREVIEW_WIDTH: Final = 900  # pixels the PDF pages are rendered at
MAX_PICTURE_SIDE: Final = 4000  # a picture preview is decoded at most this big
KIND_ICONS: Final = {"png": "file-image", "jpeg": "file-image"}
TEXT_KINDS: Final = frozenset({"text"})
OFFICE_KINDS: Final = frozenset({"docx", "pptx", "xlsx"})
ALL: Final = ""  # filter value meaning « no filter »


class IconSet:
    """Icons drawn in a colour of the theme, redrawn when the theme changes."""

    def __init__(self, ctx: UiContext) -> None:
        self._ctx = ctx
        self._items: list[tuple[QAbstractButton, str, str]] = []

    def set(self, button: QAbstractButton, name: str, role: str = "text_primary") -> None:
        self._items.append((button, name, role))
        button.setIcon(make_icon(name, getattr(self._ctx.theme.tokens, role)))

    def apply(self, tokens: Tokens) -> None:
        for button, name, role in self._items:
            button.setIcon(make_icon(name, getattr(tokens, role)))


def size_text(ctx: UiContext, size: int) -> str:
    if size < 1024 * 1024:
        return ctx.t("library.size_kb", size=max(1, round(size / 1024)))
    return ctx.t("library.size_mb", size=round(size / (1024 * 1024), 1))


def type_label(ctx: UiContext, doc_type: str | None) -> str:
    return ctx.t(f"library.type.{doc_type}") if doc_type else ""


def subtitle(ctx: UiContext, document: DocumentInfo) -> str:
    parts = [document.subject or "", type_label(ctx, document.doc_type)]
    return " · ".join(p for p in parts if p) or ctx.t("library.unclassified")


def matches(ctx: UiContext, document: DocumentInfo, query: str) -> bool:
    """Search on what the library knows now: title, file name, subject, type, chapter."""
    words = query.casefold().split()
    haystack = " ".join(
        (
            document.title,
            document.original_name,
            document.subject or "",
            type_label(ctx, document.doc_type),
            document.chapter or "",
        )
    ).casefold()
    return all(word in haystack for word in words)


class DocumentModel(QAbstractListModel):
    """The documents shown, after filtering; two lines of text and an icon per item."""

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx
        self.rows: list[DocumentInfo] = []
        self._icons: dict[str, QIcon] = {}

    def clear_icons(self) -> None:
        self._icons = {}
        if self.rows:
            self.dataChanged.emit(self.index(0), self.index(len(self.rows) - 1))

    def set_rows(self, rows: list[DocumentInfo]) -> None:
        self.beginResetModel()
        self.rows = rows
        self._icons = {}
        self.endResetModel()

    def rowCount(self, parent: QModelIndex | QPersistentModelIndex = QModelIndex()) -> int:  # noqa: B008, N802
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index: QModelIndex | QPersistentModelIndex, role: int = 0) -> object:
        if not index.isValid():
            return None
        document = self.rows[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            star = "★ " if document.favorite else ""
            return f"{star}{document.title}\n{subtitle(self._ctx, document)}"
        if role == Qt.ItemDataRole.ToolTipRole:
            return plain_tip(document.original_name)
        if role == Qt.ItemDataRole.DecorationRole:
            name = KIND_ICONS.get(document.file_kind, "file-text")
            if name not in self._icons:
                self._icons[name] = make_icon(name, self._ctx.theme.tokens.accent, 32)
            return self._icons[name]
        if role == ID_ROLE:
            return document.id
        return None


class GridDelegate(QStyledItemDelegate):
    """Grid items: icon on top, title and subtitle below, each elided to the cell width (the
    built-in icon mode cuts them much shorter)."""

    CELL: Final = QSize(220, 104)

    def __init__(self, ctx: UiContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctx = ctx

    def sizeHint(  # noqa: N802
        self, _option: QStyleOptionViewItem, _index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        return self.CELL

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        tokens = self._ctx.theme.tokens
        rect = option.rect.adjusted(4, 4, -4, -4)  # pyright: ignore[reportAttributeAccessIssue]
        state = option.state  # pyright: ignore[reportAttributeAccessIssue]
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if state & QStyle.StateFlag.State_Selected:
            painter.setBrush(QColor(tokens.bg_elevated))
        elif state & QStyle.StateFlag.State_MouseOver:
            painter.setBrush(QColor(tokens.bg_hover))
        else:
            painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(rect, 8, 8)
        icon = index.data(Qt.ItemDataRole.DecorationRole)
        if isinstance(icon, QIcon):
            icon.paint(painter, QRect(rect.center().x() - 16, rect.top() + 10, 32, 32))
        text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        title, _, sub = text.partition(chr(10))  # the model gives « title⏎subtitle »
        metrics = QFontMetrics(option.font)  # pyright: ignore[reportAttributeAccessIssue]
        width = rect.width() - 16
        line = metrics.height()
        top = rect.top() + 50
        for value, color in ((title, tokens.text_primary), (sub, tokens.text_secondary)):
            painter.setPen(QColor(color))
            elided = metrics.elidedText(value, Qt.TextElideMode.ElideRight, width)
            painter.drawText(
                QRect(rect.left() + 8, top, width, line), Qt.AlignmentFlag.AlignHCenter, elided
            )
            top += line + 2
        painter.restore()


class InertDocument(QTextDocument):
    """A document that never loads a resource it refers to (it only counts the requests)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.refused = 0

    def loadResource(self, type: int, name: QUrl | str, /) -> Any:  # noqa: N802
        self.refused += 1
        _log.debug("Preview: resource of type %d not loaded", type)
        return None


class SafeTextBrowser(QTextBrowser):
    """Shows Markdown as data: links are never followed and **nothing it refers to is
    loaded**. A picture on a network path (``\\\\server\\x.png``) would make Windows contact
    that machine with the account's credentials, and a local path would read files the
    document has no business showing.

    Overriding ``loadResource`` is not enough: Qt's image handler then reads local and
    network files by itself. So HTML is not interpreted at all, and Markdown pictures are
    removed from the document before it is laid out, replaced by a short text.
    """

    def __init__(self, placeholder: str = "[image]", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._placeholder = placeholder
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self.setSearchPaths([])

    def show_markdown(self, text: str) -> None:
        document = InertDocument(self)
        # No HTML at all: it could point to pictures in many places (backgrounds, styles);
        # written HTML is shown as plain text. Parsing alone loads nothing; layout would.
        features = QTextDocument.MarkdownFeature
        document.setMarkdown(text, features.MarkdownDialectGitHub | features.MarkdownNoHTML)
        images: list[tuple[int, int]] = []
        block = document.begin()
        while block.isValid():
            fragments = block.begin()
            while not fragments.atEnd():
                fragment = fragments.fragment()
                if fragment.isValid() and fragment.charFormat().isImageFormat():
                    images.append((fragment.position(), fragment.length()))
                fragments += 1
            block = block.next()
        for position, length in reversed(images):
            cursor = QTextCursor(document)
            cursor.setPosition(position)
            cursor.setPosition(position + length, QTextCursor.MoveMode.KeepAnchor)
            cursor.insertText(self._placeholder, QTextCharFormat())
        if images:
            _log.info("Markdown preview: %d picture(s) not loaded", len(images))
        self.setDocument(document)


def confirm(parent: QWidget, title: str, text: str) -> bool:
    """Ask a yes/cancel question, Cancel by default, without reading ``text`` as HTML (it
    may contain a document title)."""
    box = QMessageBox(
        QMessageBox.Icon.Question,
        title,
        text,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
        parent,
    )
    box.setTextFormat(Qt.TextFormat.PlainText)
    box.setDefaultButton(QMessageBox.StandardButton.Cancel)
    return box.exec() == QMessageBox.StandardButton.Yes


HIGHLIGHT: Final = "#FFE680"  # highlighter yellow, drawn over a white page in any theme
HIGHLIGHT_SELECTED: Final = "#FFC94D"


class PageView(QWidget):
    """A page or a picture, with the highlights of the page drawn over it.

    In highlight mode, dragging the mouse draws the area to highlight; otherwise a click
    on a highlight selects it.
    """

    area_selected = Signal(object)  # Rect: fractions of the page, origin at the top left
    annotation_clicked = Signal(int)

    MIN_DRAG: Final = 6  # pixels: a smaller drag is a click, not an area

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx
        self._pixmap: QPixmap | None = None
        self._highlights: list[tuple[int, tuple[Rect, ...]]] = []
        self.selected_id: int | None = None
        self._selecting = False
        self._origin: QPoint | None = None
        self._current: QPoint | None = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def setPixmap(self, pixmap: QPixmap) -> None:  # noqa: N802 - same name as QLabel
        self._pixmap = pixmap
        self.setFixedHeight(max(1, pixmap.height()))
        self.update()

    def pixmap(self) -> QPixmap | None:
        return self._pixmap

    def clear(self) -> None:
        self._pixmap = None
        self._highlights = []
        self.update()

    def set_highlights(self, highlights: list[tuple[int, tuple[Rect, ...]]]) -> None:
        self._highlights = highlights
        self.update()

    def set_selecting(self, on: bool) -> None:
        self._selecting = on
        self._origin = self._current = None
        cursor = Qt.CursorShape.CrossCursor if on else Qt.CursorShape.ArrowCursor
        self.setCursor(cursor)
        self.update()

    def page_rect(self) -> QRect:
        if self._pixmap is None:
            return QRect()
        left = max(0, (self.width() - self._pixmap.width()) // 2)
        return QRect(left, 0, self._pixmap.width(), self._pixmap.height())

    def to_page(self, rect: Rect) -> QRectF:
        page = self.page_rect()
        x0, y0, x1, y1 = rect
        return QRectF(
            page.left() + x0 * page.width(),
            page.top() + y0 * page.height(),
            (x1 - x0) * page.width(),
            (y1 - y0) * page.height(),
        )

    def to_fractions(self, a: QPoint, b: QPoint) -> Rect:
        page = self.page_rect()
        width, height = max(1, page.width()), max(1, page.height())

        def fx(x: int) -> float:
            return min(max((x - page.left()) / width, 0.0), 1.0)

        def fy(y: int) -> float:
            return min(max((y - page.top()) / height, 0.0), 1.0)

        return (
            min(fx(a.x()), fx(b.x())),
            min(fy(a.y()), fy(b.y())),
            max(fx(a.x()), fx(b.x())),
            max(fy(a.y()), fy(b.y())),
        )

    def annotation_at(self, point: QPoint) -> int | None:
        for annotation_id, rects in reversed(self._highlights):
            if any(self.to_page(r).contains(QPointF(point)) for r in rects):
                return annotation_id
        return None

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        super().paintEvent(event)
        if self._pixmap is None:
            return
        tokens = self._ctx.theme.tokens
        painter = QPainter(self)
        page = self.page_rect()
        painter.drawPixmap(page.topLeft(), self._pixmap)
        painter.setPen(Qt.PenStyle.NoPen)
        # Like a highlighter on paper: multiplied, so the text under it stays as dark. The
        # page is always rendered on white, whatever the theme.
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply)
        for annotation_id, rects in self._highlights:
            selected = annotation_id == self.selected_id
            painter.setBrush(QColor(HIGHLIGHT_SELECTED if selected else HIGHLIGHT))
            for rect in rects:
                painter.drawRect(self.to_page(rect))
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        if self._origin is not None and self._current is not None:
            fill = QColor(tokens.accent)
            fill.setAlpha(40)
            painter.setBrush(fill)
            painter.setPen(QColor(tokens.accent))
            painter.drawRect(QRect(self._origin, self._current).normalized())
        painter.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        point = event.position().toPoint()
        if self._pixmap is None or not self.page_rect().contains(point):
            return super().mousePressEvent(event)
        if self._selecting:
            self._origin = self._current = point
        else:
            found = self.annotation_at(point)
            if found is not None:
                self.annotation_clicked.emit(found)
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._origin is not None:
            self._current = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._origin is None:
            return super().mouseReleaseEvent(event)
        end = event.position().toPoint()
        origin, self._origin, self._current = self._origin, None, None
        self.update()
        drag = end - origin
        if abs(drag.x()) >= self.MIN_DRAG or abs(drag.y()) >= self.MIN_DRAG:
            self.area_selected.emit(self.to_fractions(origin, end))


class AnnotationsPanel(QWidget):
    """The highlighted passages of the document and their notes."""

    go_to = Signal(object)  # AnnotationInfo
    save_note = Signal(int, str)
    delete_requested = Signal(int)

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx
        t = ctx.t
        self._items: list[AnnotationInfo] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(8)
        self.empty = plain_label()
        self.empty.setObjectName("Secondary")
        self.empty.setWordWrap(True)
        layout.addWidget(self.empty)
        self.list = QListWidget()
        self.list.setObjectName("BackupList")
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.list.currentRowChanged.connect(self._on_row)
        layout.addWidget(self.list, 1)
        self.quote = plain_label()
        self.quote.setObjectName("Caption")
        self.quote.setWordWrap(True)
        self.quote.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.quote)
        self.note = QPlainTextEdit()
        self.note.setObjectName("PreviewText")
        self.note.setPlaceholderText(t("library.annotation.note_placeholder"))
        self.note.setMaximumHeight(110)
        layout.addWidget(self.note)
        buttons = QHBoxLayout()
        self.save_button = primary_button(t("library.annotation.save_note"), self._save)
        self.go_button = secondary_button(t("library.annotation.go_to"), self._go)
        self.delete_button = QPushButton(t("library.annotation.delete"))
        self.delete_button.setObjectName("DangerButton")
        self.delete_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.delete_button.clicked.connect(self._delete)
        buttons.addWidget(self.save_button)
        buttons.addWidget(self.go_button)
        buttons.addStretch(1)
        buttons.addWidget(self.delete_button)
        layout.addLayout(buttons)
        self.show_annotations([], pdf=False)

    @property
    def current(self) -> AnnotationInfo | None:
        row = self.list.currentRow()
        return self._items[row] if 0 <= row < len(self._items) else None

    def show_annotations(self, items: list[AnnotationInfo], pdf: bool) -> None:
        t = self._ctx.t
        keep = self.current.id if self.current is not None else None
        self._items = items
        self.list.blockSignals(True)
        self.list.clear()
        for item in items:
            quote = _short(item.quote) or t("library.annotation.area")
            text = t("library.annotation.item", page=item.page + 1, quote=quote)
            if item.note:
                text += " — " + _short(item.note, 60)
            self.list.addItem(text)
        self.list.blockSignals(False)
        self.empty.setText(
            t("library.annotation.empty") if pdf else t("library.annotation.only_pdf")
        )
        self.empty.setVisible(not items)
        self.list.setVisible(bool(items))
        self.select(keep)

    def select(self, annotation_id: int | None) -> None:
        row = next((i for i, a in enumerate(self._items) if a.id == annotation_id), -1)
        if row < 0 and self._items:
            row = 0
        self.list.setCurrentRow(row)
        self._on_row(row)

    def _on_row(self, _row: int) -> None:
        current = self.current
        for widget in (self.quote, self.note, self.save_button, self.go_button):
            widget.setVisible(current is not None)
        self.delete_button.setVisible(current is not None)
        if current is None:
            return
        self.quote.setText(
            "« " + current.quote + " »" if current.quote else self._ctx.t("library.annotation.area")
        )
        self.note.setPlainText(current.note)

    def _save(self) -> None:
        if self.current is not None:
            self.save_note.emit(self.current.id, self.note.toPlainText())

    def _go(self) -> None:
        if self.current is not None:
            self.go_to.emit(self.current)

    def _delete(self) -> None:
        if self.current is not None:
            self.delete_requested.emit(self.current.id)


def _short(text: str, limit: int = 80) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


class PreviewPane(QWidget):
    """Shows the stored copy: PDF pages, picture, text or Markdown, or the extracted text."""

    open_external = Signal()
    highlight_requested = Signal(int, object)  # page (from 0), Rect

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx
        self._annotations: list[AnnotationInfo] = []
        self._pdf: Path | None = None
        self._page = 0
        self._pages = 0
        self._source: QPixmap | None = None
        self.icons = IconSet(ctx)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(8)
        self.note = plain_label()
        self.note.setWordWrap(True)
        self.note.setObjectName("Caption")
        layout.addWidget(self.note)

        nav = QHBoxLayout()
        self.previous_button = secondary_button("", lambda: self.show_page(self._page - 1))
        self.icons.set(self.previous_button, "chevron-left")
        self.previous_button.setToolTip(ctx.t("library.preview.previous"))
        self.previous_button.setAccessibleName(ctx.t("library.preview.previous"))
        self.next_button = secondary_button("", lambda: self.show_page(self._page + 1))
        self.icons.set(self.next_button, "chevron-right")
        self.next_button.setToolTip(ctx.t("library.preview.next"))
        self.next_button.setAccessibleName(ctx.t("library.preview.next"))
        self.page_label = plain_label()
        self.page_label.setObjectName("Secondary")
        nav.addWidget(self.previous_button)
        nav.addWidget(self.page_label)
        nav.addWidget(self.next_button)
        nav.addStretch(1)
        self.highlight_button = secondary_button(ctx.t("library.highlight"), lambda: None)
        self.highlight_button.setCheckable(True)
        self.highlight_button.setToolTip(ctx.t("library.highlight_tip"))
        self.icons.set(self.highlight_button, "highlighter")
        self.highlight_button.toggled.connect(self._on_highlight_toggled)
        nav.addWidget(self.highlight_button)
        self.nav = QWidget()
        self.nav.setLayout(nav)
        nav.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.nav)

        self.stack = QStackedWidget()
        self.image = PageView(ctx)
        self.image.area_selected.connect(self._on_area_selected)
        self.image_scroll = QScrollArea()
        self.image_scroll.setWidgetResizable(True)
        self.image_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.image_scroll.setWidget(self.image)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setObjectName("PreviewText")
        self.markdown = SafeTextBrowser(ctx.t("library.preview.image_removed"))
        self.markdown.setObjectName("PreviewText")
        for widget in (self.image_scroll, self.text, self.markdown):
            self.stack.addWidget(widget)
        layout.addWidget(self.stack, 1)

        self.external_button = secondary_button(
            ctx.t("library.open_external"), self.open_external.emit
        )
        self.icons.set(self.external_button, "external-link")
        layout.addWidget(self.external_button, 0, Qt.AlignmentFlag.AlignLeft)

    def show_document(self, document: DocumentInfo, stored: Path, units: list[UnitInfo]) -> None:
        t = self._ctx.t
        self._pdf = None
        self.image.clear()
        self.highlight_button.setChecked(False)
        self.nav.setVisible(False)
        self.external_button.setVisible(document.file_kind in OFFICE_KINDS)
        self.note.setText(self._note(document, units))
        self.note.setVisible(bool(self.note.text()))
        kind = document.file_kind
        try:
            if kind == "pdf":
                self._pdf = stored
                self._pages = pdf_page_count(stored)
                self.nav.setVisible(True)
                for widget in (self.previous_button, self.page_label, self.next_button):
                    widget.setVisible(self._pages > 1)
                self.show_page(0)
            elif kind in {"png", "jpeg"}:
                self._show_picture(stored)
            elif kind == "markdown":
                self.markdown.show_markdown(stored.read_text(encoding="utf-8", errors="replace"))
                self.stack.setCurrentWidget(self.markdown)
            elif kind in TEXT_KINDS:
                self.text.setPlainText(stored.read_text(encoding="utf-8", errors="replace"))
                self.stack.setCurrentWidget(self.text)
            else:  # Office: the extracted text, unit by unit
                blocks = [
                    f"— {t(f'library.unit.{u.kind}', ref=u.ref)} —\n{u.text.strip()}" for u in units
                ]
                self.text.setPlainText("\n\n".join(blocks) or t("library.preview.no_text"))
                self.stack.setCurrentWidget(self.text)
        except (OSError, ValueError, RuntimeError) as exc:  # damaged copy, PDFium error…
            _log.warning("Preview of document %d failed: %s", document.id, exc)
            self.text.setPlainText(t("library.preview.failed"))
            self.stack.setCurrentWidget(self.text)

    def _note(self, document: DocumentInfo, units: list[UnitInfo]) -> str:
        t = self._ctx.t
        if document.status == DocumentStatus.NEEDS_OCR:
            return t("library.preview.needs_ocr")
        scores = [u.ocr_confidence for u in units if u.ocr_confidence is not None]
        if not scores:
            return t("library.preview.office") if document.file_kind in OFFICE_KINDS else ""
        average = round(sum(scores) / len(scores))
        key = "library.preview.ocr_low" if average < LOW_CONFIDENCE else "library.preview.ocr"
        text = t(key, confidence=average)
        if document.status == DocumentStatus.OCR_PARTIAL:
            text += " " + t("library.preview.ocr_partial")
        return text

    @property
    def current_page(self) -> int:
        return self._page

    def _on_highlight_toggled(self, on: bool) -> None:
        self.image.set_selecting(on)

    def _on_area_selected(self, area: Rect) -> None:
        self.highlight_requested.emit(self._page, area)

    def set_annotations(self, annotations: list[AnnotationInfo]) -> None:
        self._annotations = annotations
        self._show_highlights()

    def _show_highlights(self) -> None:
        shown = [(a.id, a.rects) for a in self._annotations if a.page == self._page]
        self.image.set_highlights(shown if self._pdf is not None else [])

    def refresh_page(self) -> None:
        if self._pdf is not None:
            self.show_page(self._page)

    def show_unit(self, kind: str, ref: str) -> None:
        """Show the page of a PDF, or scroll the extracted text to the unit."""
        if self._pdf is not None and kind == "page" and ref.isdigit():
            self.show_page(int(ref) - 1)
            return
        if self.stack.currentWidget() is self.text:
            marker = "— " + self._ctx.t(f"library.unit.{kind}", ref=ref) + " —"
            self.text.moveCursor(QTextCursor.MoveOperation.Start)
            if self.text.find(marker):
                self.text.ensureCursorVisible()

    def show_page(self, page: int) -> None:
        if self._pdf is None or not 0 <= page < max(1, self._pages):
            return
        self._page = page
        self._show_highlights()
        data = render_pdf_page_png(self._pdf, page, PREVIEW_WIDTH)
        pixmap = QPixmap()
        pixmap.loadFromData(data, "PNG")
        self._set_pixmap(pixmap)
        self.page_label.setText(
            self._ctx.t("library.preview.page", page=page + 1, pages=self._pages)
        )
        self.previous_button.setEnabled(page > 0)
        self.next_button.setEnabled(page < self._pages - 1)

    def _show_picture(self, stored: Path) -> None:
        reader = QImageReader(str(stored))
        reader.setAutoTransform(True)
        size = reader.size()
        if size.isValid() and max(size.width(), size.height()) > MAX_PICTURE_SIDE:
            reader.setScaledSize(
                size.scaled(MAX_PICTURE_SIDE, MAX_PICTURE_SIDE, Qt.AspectRatioMode.KeepAspectRatio)
            )
        image = reader.read()
        if image.isNull():
            raise ValueError(reader.errorString())
        self._set_pixmap(QPixmap.fromImage(image))

    def _set_pixmap(self, pixmap: QPixmap) -> None:
        self._source = pixmap
        self._fit()
        self.stack.setCurrentWidget(self.image_scroll)

    def _fit(self) -> None:
        """Show the page or picture at the width of the pane (never enlarged)."""
        if self._source is None:
            return
        scrollbar = self.image_scroll.verticalScrollBar().sizeHint().width()
        width = max(200, self.image_scroll.width() - scrollbar - 4)
        pixmap = self._source
        if pixmap.width() > width:
            pixmap = pixmap.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)
        self.image.setPixmap(pixmap)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit()


class MetadataForm(QWidget):
    """Editable metadata; the automatic classification is a proposal until validated."""

    saved = Signal(int)

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx
        self._document: DocumentInfo | None = None
        t = ctx.t
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(10)
        self.proposal = plain_label(t("library.proposal"))
        self.proposal.setObjectName("ProposalBanner")
        self.proposal.setWordWrap(True)
        layout.addWidget(self.proposal)

        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)
        self.title = QLineEdit()
        self.title.setMaxLength(300)
        self.subject = QComboBox()
        self.subject.setEditable(True)
        self.subject.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.doc_type = QComboBox()
        self.doc_type.addItem(t("library.type.none"), "")
        for kind in DocType:
            self.doc_type.addItem(t(f"library.type.{kind.value}"), kind.value)
        self.chapter = QComboBox()
        self.chapter.setEditable(True)
        self.chapter.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.has_date = QCheckBox(t("library.has_date"))
        self.doc_date = QDateEdit()
        self.doc_date.setCalendarPopup(True)
        self.doc_date.setDisplayFormat("dd/MM/yyyy")
        self.has_date.toggled.connect(self.doc_date.setEnabled)
        dates = QHBoxLayout()
        dates.addWidget(self.has_date)
        dates.addWidget(self.doc_date, 1)
        date_row = QWidget()
        date_row.setLayout(dates)
        dates.setContentsMargins(0, 0, 0, 0)
        self.favorite = QCheckBox(t("library.favorite"))
        form_row(form, t("library.field.title"), self.title)
        form_row(form, t("library.field.subject"), self.subject)
        form_row(form, t("library.field.type"), self.doc_type)
        form_row(form, t("library.field.chapter"), self.chapter)
        form_row(form, t("library.field.date"), date_row)
        form.addRow("", self.favorite)
        layout.addLayout(form)

        self.error = plain_label()
        self.error.setWordWrap(True)
        set_tone(self.error, "danger")
        self.error.setVisible(False)
        layout.addWidget(self.error)
        self.save_button = primary_button(t("library.validate"), self.save)
        layout.addWidget(self.save_button, 0, Qt.AlignmentFlag.AlignLeft)

        self.facts = plain_label()
        self.facts.setObjectName("Caption")
        self.facts.setWordWrap(True)
        self.facts.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addSpacing(6)
        layout.addWidget(self.facts)
        layout.addStretch(1)

    def show_document(
        self, document: DocumentInfo, subjects: Sequence[str], chapters: Sequence[str]
    ) -> None:
        self._document = document
        t = self._ctx.t
        self.proposal.setVisible(not document.metadata_confirmed)
        self.save_button.setText(
            t("library.save") if document.metadata_confirmed else t("library.validate")
        )
        self.error.setVisible(False)
        self.title.setText(document.title)
        _fill(self.subject, subjects, document.subject or "")
        _fill(self.chapter, chapters, document.chapter or "")
        self.doc_type.setCurrentIndex(max(0, self.doc_type.findData(document.doc_type or "")))
        self.has_date.setChecked(document.doc_date is not None)
        self.doc_date.setEnabled(document.doc_date is not None)
        when = document.doc_date or document.imported_at.date()
        self.doc_date.setDate(QDate(when.year, when.month, when.day))
        self.favorite.setChecked(document.favorite)
        status = t(f"library.status.{document.status}")
        imported = document.imported_at.astimezone().strftime("%d/%m/%Y %H:%M")
        self.facts.setText(
            t(
                "library.facts",
                name=document.original_name,
                size=size_text(self._ctx, document.size_bytes),
                units=document.unit_count,
                imported=imported,
                status=status,
                version=document.version,
            )
        )

    def save(self) -> None:
        if self._document is None:
            return
        title = self.title.text().strip()
        if not title:
            self.error.setText(self._ctx.t("library.error.title"))
            self.error.setVisible(True)
            return
        when: date | None = None
        if self.has_date.isChecked():
            picked = self.doc_date.date()
            when = date(picked.year(), picked.month(), picked.day())
        metadata = Metadata(
            title=title,
            subject=self.subject.currentText(),
            doc_type=self.doc_type.currentData() or None,
            chapter=self.chapter.currentText(),
            doc_date=when,
            favorite=self.favorite.isChecked(),
        )
        self._ctx.services.library.update_metadata(self._document.id, metadata)
        self.saved.emit(self._document.id)


def _fill(combo: QComboBox, values: Sequence[str], current: str) -> None:
    combo.clear()
    combo.addItems(sorted({v for v in values if v}, key=str.casefold))
    combo.setEditText(current)


class PassageList(QWidget):
    """Passages of the courses that answer the search: one row per page, slide, sheet or
    section, with the words around the match. A click opens the document at that place."""

    open_passage = Signal(object)  # SearchHit

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx
        self._hits: list[SearchHit] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.status = plain_label()
        self.status.setObjectName("Caption")
        self.status.setWordWrap(True)
        self.list = QListWidget()
        self.list.setObjectName("PassageList")
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.list.setAccessibleName(ctx.t("library.passages.title"))
        self.list.itemActivated.connect(self._activate)
        self.list.itemClicked.connect(self._activate)
        layout.addWidget(self.list, 1)
        layout.addWidget(self.status)

    @property
    def hits(self) -> list[SearchHit]:
        return list(self._hits)

    def show_hits(self, hits: Sequence[SearchHit], status: str) -> None:
        t = self._ctx.t
        self._hits = list(hits)
        self.list.clear()
        for hit in hits:
            where = t(f"library.unit.{hit.unit_kind}", ref=hit.unit_ref)
            item = QListWidgetItem(f"{hit.title} · {where}\n{hit.snippet}")
            item.setToolTip(plain_tip(hit.text))
            self.list.addItem(item)
        self.status.setText(status)
        self.status.setVisible(bool(status))

    def _activate(self, item: QListWidgetItem) -> None:
        row = self.list.row(item)
        if 0 <= row < len(self._hits):
            self.open_passage.emit(self._hits[row])


PASSAGE_CANDIDATES: Final = 40  # asked to the index, before the filters
PASSAGES_SHOWN: Final = 20
SEMANTIC_DELAY_MS: Final = 350  # meaning search once typing pauses


class LibraryScreen(QWidget):
    documents_changed = Signal()  # import finished, metadata saved, document deleted

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx
        self._library = ctx.services.library
        self._all: list[DocumentInfo] = []
        self._import: tuple[TaskHandle[ImportReport], ImportReport] | None = None
        self._current: int | None = None
        self.icons = IconSet(ctx)
        self.setAcceptDrops(True)
        t = ctx.t
        tokens = ctx.theme.tokens

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        # Toolbar: search, filters, view, import
        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.search = text_field(t("library.search_placeholder"))
        self.search.setAccessibleName(t("library.search_placeholder"))
        self.search.textChanged.connect(self.apply_filters)
        self.subject_filter = QComboBox()
        self.type_filter = QComboBox()
        self.chapter_filter = QComboBox()
        for combo, name in (
            (self.subject_filter, "library.filter.subject"),
            (self.type_filter, "library.filter.type"),
            (self.chapter_filter, "library.filter.chapter"),
        ):
            combo.setAccessibleName(t(name))
            combo.setToolTip(t(name))
            combo.currentIndexChanged.connect(self.apply_filters)
        self.favorites_only = self._toggle("star", t("library.filter.favorites"))
        self.favorites_only.toggled.connect(self.apply_filters)
        self.list_button = self._toggle("list", t("library.view.list"))
        self.grid_button = self._toggle("grid", t("library.view.grid"))
        self.list_button.setChecked(True)
        self.list_button.clicked.connect(lambda: self.set_view("list"))
        self.grid_button.clicked.connect(lambda: self.set_view("grid"))
        self.import_files_button = primary_button(t("library.import_files"), self.pick_files)
        self.icons.set(self.import_files_button, "upload", "on_primary")
        self.import_folder_button = secondary_button(t("library.import_folder"), self.pick_folder)
        self.icons.set(self.import_folder_button, "folder")
        self.moodle_button = secondary_button(t("library.import_moodle"), self.open_moodle)
        self.icons.set(self.moodle_button, "download")
        bar.addWidget(self.search, 1)
        for widget in (self.moodle_button, self.import_folder_button, self.import_files_button):
            bar.addWidget(widget)
        filters = QHBoxLayout()
        filters.setSpacing(8)
        for widget in (self.subject_filter, self.type_filter, self.chapter_filter):
            widget.setMinimumWidth(170)
            filters.addWidget(widget, 1)
        filters.addStretch(1)
        for widget in (self.favorites_only, self.list_button, self.grid_button):
            filters.addWidget(widget)
        root.addLayout(bar)
        root.addLayout(filters)

        # Import progress (only while importing) and the last report
        self.progress_card = Card()
        row = QHBoxLayout()
        row.setSpacing(12)
        self.progress_label = plain_label()
        self.progress_label.setWordWrap(True)
        self.progress_bar = ProgressBar()
        self.cancel_button = secondary_button(t("library.cancel_import"), self.cancel_import)
        self.close_report_button = secondary_button(t("library.close_report"), self._close_report)
        row.addWidget(self.progress_label, 1)
        row.addWidget(self.cancel_button)
        row.addWidget(self.close_report_button)
        self.progress_card.body.addLayout(row)
        self.progress_card.body.addWidget(self.progress_bar)
        self.report_details = plain_label()
        self.report_details.setObjectName("Caption")
        self.report_details.setWordWrap(True)
        self.report_details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.progress_card.body.addWidget(self.report_details)
        self.progress_card.setVisible(False)
        root.addWidget(self.progress_card)

        # Documents (or the empty state) and the selected document
        self.content = QStackedWidget()
        self.empty = EmptyState(
            "library",
            t("library.empty.title"),
            t("library.empty.text"),
            tokens,
            (t("library.import_files"), self.pick_files),
        )
        self.no_match = EmptyState(
            "search", t("library.no_match.title"), t("library.no_match.text"), tokens
        )
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.model = DocumentModel(ctx)
        self.view = QListView()
        self.view.setObjectName("DocumentList")
        self.view.setMouseTracking(True)  # hover highlight in the grid
        self._list_delegate = QStyledItemDelegate(self.view)
        self._grid_delegate = GridDelegate(ctx, self.view)
        self.view.setModel(self.model)
        self.view.setUniformItemSizes(True)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.view.setWordWrap(True)
        self.view.setAccessibleName(t("screen.library"))
        self.view.selectionModel().currentChanged.connect(self._on_current)
        self.passages = PassageList(ctx)
        self.passages.open_passage.connect(self.open_passage)
        self.list_stack = QStackedWidget()
        self.list_stack.addWidget(self.view)
        self.list_stack.addWidget(self.no_match)
        self.list_stack.addWidget(self.passages)
        self.documents_mode = self._toggle("library", t("library.mode.documents", count=0))
        self.passages_mode = self._toggle("file-text", t("library.mode.passages", count=0))
        for button in (self.documents_mode, self.passages_mode):
            button.setObjectName("SecondaryButton")
            button.setToolTip("")
        self.documents_mode.clicked.connect(lambda: self.set_list_mode("documents"))
        self.passages_mode.clicked.connect(lambda: self.set_list_mode("passages"))
        modes = QHBoxLayout()
        modes.setContentsMargins(0, 0, 0, 0)
        modes.setSpacing(6)
        modes.addWidget(self.documents_mode)
        modes.addWidget(self.passages_mode)
        modes.addStretch(1)
        self.mode_bar = QWidget()
        self.mode_bar.setLayout(modes)
        self.mode_bar.setVisible(False)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)
        left_layout.addWidget(self.mode_bar)
        left_layout.addWidget(self.list_stack, 1)
        self.splitter.addWidget(left)
        self._list_mode = "documents"
        self._mode_chosen = False
        self._passage_hits: list[SearchHit] = []
        self._allowed: set[int] = set()
        self._semantic_state = "none"  # none, pending, done
        self._semantic_timer = QTimer(self)
        self._semantic_timer.setSingleShot(True)
        self._semantic_timer.setInterval(SEMANTIC_DELAY_MS)
        self._semantic_timer.timeout.connect(self._search_semantic)
        ctx.search.changed.connect(self._on_search_changed)

        self.detail = Card()
        self.detail.setMinimumWidth(380)
        head = QHBoxLayout()
        self.detail_title = plain_label()
        self.detail_title.setObjectName("CardTitle")
        self.detail_title.setWordWrap(True)
        self.favorite_button = self._toggle("star", t("library.favorite"))
        self.favorite_button.clicked.connect(self._toggle_favorite)
        self.open_button = secondary_button("", self.open_external)
        self.icons.set(self.open_button, "external-link")
        self.open_button.setToolTip(t("library.open_external"))
        self.open_button.setAccessibleName(t("library.open_external"))
        self.delete_button = QPushButton()
        self.delete_button.setObjectName("DangerButton")
        self.icons.set(self.delete_button, "trash", "danger")
        self.delete_button.setToolTip(t("library.delete"))
        self.delete_button.setAccessibleName(t("library.delete"))
        self.delete_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.delete_button.clicked.connect(self.delete_current)
        head.addWidget(self.detail_title, 1)
        for widget in (self.favorite_button, self.open_button, self.delete_button):
            head.addWidget(widget, 0, Qt.AlignmentFlag.AlignTop)
        self.detail.body.addLayout(head)
        self.tabs = QTabWidget()
        self.preview = PreviewPane(ctx)
        self.preview.open_external.connect(self.open_external)
        self.preview.highlight_requested.connect(self.add_highlight)
        self.preview.image.annotation_clicked.connect(self.show_annotation)
        self.annotations = AnnotationsPanel(ctx)
        self.annotations.go_to.connect(self._go_to_annotation)
        self.annotations.save_note.connect(self._save_note)
        self.annotations.delete_requested.connect(self._delete_annotation)
        self.metadata = MetadataForm(ctx)
        self.metadata.saved.connect(self._on_saved)
        self.versions = QListWidget()
        self.versions.setObjectName("BackupList")
        self.versions.itemActivated.connect(self._on_version)
        self.versions.itemClicked.connect(self._on_version)
        self.tabs.addTab(self.preview, t("library.tab.preview"))
        self.tabs.addTab(self.annotations, t("library.tab.annotations"))
        self.tabs.addTab(self.metadata, t("library.tab.info"))
        self.tabs.addTab(self.versions, t("library.tab.versions"))
        self.detail.body.addWidget(self.tabs, 1)
        self.splitter.addWidget(self.detail)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 2)
        self.content.addWidget(self.empty)
        self.content.addWidget(self.splitter)
        root.addWidget(self.content, 1)

        # Replaced in tests: no modal window.
        self.ask_moodle: Callable[[UiContext, QWidget | None], MoodleDialog | None] = ask_courses
        self._timer = QTimer(self)
        self._timer.setInterval(POLL_MS)
        self._timer.timeout.connect(self._poll_import)
        self.set_view("list")
        ctx.settings.changed.connect(self._on_settings_changed)
        ctx.theme.changed.connect(self._on_theme)
        ctx.events.task_finished.connect(self._on_task_finished)
        self.refresh()
        if ctx.services.resumed_import is not None:  # interrupted last time: show it
            self._follow(ctx.services.resumed_import)

    # ------------------------------------------------------------------ header and view

    def _on_theme(self, tokens: Tokens) -> None:
        self.icons.apply(tokens)
        self.preview.icons.apply(tokens)
        self.model.clear_icons()
        for state, icon in ((self.empty, "library"), (self.no_match, "search")):
            state.icon_label.setPixmap(make_icon(icon, tokens.text_secondary, 32).pixmap(32, 32))
        if self._current is not None and self.preview.stack.currentWidget() is not None:
            self.preview.refresh_page()

    def _on_task_finished(self, event: TaskFinished) -> None:
        """Background work may have changed documents (deferred OCR, resumed import).

        Only those tasks: searches and checks finish all the time, and refreshing then would
        reset the search the student is reading."""
        if self.importing or event.title not in {self._ctx.t(k) for k in TEXT_TASKS}:
            return
        current = self._current
        self.refresh()
        if not self.search.text().strip():
            self.select_document(current)  # it may clear filters: not during a search

    def header_texts(self) -> tuple[str, str]:
        count = len(self._all)
        if count == 0:
            subtitle_text = self._ctx.t("library.subtitle_empty")
        elif count == 1:
            subtitle_text = self._ctx.t("library.subtitle_one")
        else:
            subtitle_text = self._ctx.t("library.subtitle", count=count)
        return self._ctx.t("screen.library"), subtitle_text

    def _toggle(self, icon: str, tip: str) -> QPushButton:
        button = QPushButton()
        button.setObjectName("SecondaryButton")
        button.setCheckable(True)
        self.icons.set(button, icon)
        button.setToolTip(tip)
        button.setAccessibleName(tip)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button

    def set_view(self, mode: str) -> None:
        grid = mode == "grid"
        self.list_button.setChecked(not grid)
        self.grid_button.setChecked(grid)
        if grid:
            self.view.setViewMode(QListView.ViewMode.IconMode)
            self.view.setItemDelegate(self._grid_delegate)
            self.view.setIconSize(QSize(32, 32))
            self.view.setGridSize(GridDelegate.CELL)
            self.view.setResizeMode(QListView.ResizeMode.Adjust)
            self.view.setMovement(QListView.Movement.Static)
        else:
            self.view.setViewMode(QListView.ViewMode.ListMode)
            self.view.setItemDelegate(self._list_delegate)
            self.view.setIconSize(QSize(28, 28))
            self.view.setGridSize(QSize())
        self.view.setWordWrap(True)

    # ------------------------------------------------------------------ data

    def refresh(self) -> None:
        self._all = self._library.documents()
        self._fill_filter(self.subject_filter, "library.filter.all_subjects", self._subjects())
        types = sorted({d.doc_type for d in self._all if d.doc_type})
        self._fill_filter(
            self.type_filter,
            "library.filter.all_types",
            [(type_label(self._ctx, k), k) for k in types],
        )
        chapters = sorted({d.chapter for d in self._all if d.chapter}, key=str.casefold)
        self._fill_filter(
            self.chapter_filter, "library.filter.all_chapters", [(c, c) for c in chapters]
        )
        self.content.setCurrentWidget(self.splitter if self._all else self.empty)
        self.apply_filters()

    def _subjects(self) -> list[tuple[str, str]]:
        subjects = sorted({d.subject for d in self._all if d.subject}, key=str.casefold)
        return [(s, s) for s in subjects]

    def _fill_filter(
        self, combo: QComboBox, all_key: str, items: Sequence[tuple[str, str]]
    ) -> None:
        current = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(self._ctx.t(all_key), ALL)
        for label, value in items:
            combo.addItem(label, value)
        combo.setCurrentIndex(max(0, combo.findData(current)))
        combo.setEnabled(bool(items))
        combo.blockSignals(False)

    def apply_filters(self) -> None:
        subject = self.subject_filter.currentData() or ALL
        doc_type = self.type_filter.currentData() or ALL
        chapter = self.chapter_filter.currentData() or ALL
        query = self.search.text().strip()
        allowed = [
            d
            for d in self._all
            if (not subject or d.subject == subject)
            and (not doc_type or d.doc_type == doc_type)
            and (not chapter or d.chapter == chapter)
            and (not self.favorites_only.isChecked() or d.favorite)
        ]
        rows = [d for d in allowed if not query or matches(self._ctx, d, query)]
        rows.sort(key=lambda d: d.title.casefold())
        self.model.set_rows(rows)
        self._allowed = {d.id for d in allowed}
        if query:
            self._passage_hits = self._ctx.search.keywords(query, PASSAGE_CANDIDATES).hits
            self._semantic_state = "none"
            self._semantic_timer.start()
        else:
            self._passage_hits = []
            self._mode_chosen = False
            self._semantic_timer.stop()
        self._show_list(rows)
        if self._list_mode == "passages":
            return  # the detail keeps the document the student is reading
        keep = self._current if any(d.id == self._current for d in rows) else None
        if keep is None and rows:
            keep = rows[0].id
        self.select_document(keep)

    # ------------------------------------------------------------------ passages

    def _visible_hits(self) -> list[SearchHit]:
        hits = [h for h in self._passage_hits if h.document_id in self._allowed]
        return hits[:PASSAGES_SHOWN]

    def _show_list(self, rows: Sequence[DocumentInfo]) -> None:
        t = self._ctx.t
        query = bool(self.search.text().strip())
        hits = self._visible_hits()
        self.mode_bar.setVisible(query)
        self.documents_mode.setText(t("library.mode.documents", count=len(rows)))
        self.passages_mode.setText(t("library.mode.passages", count=len(hits)))
        if not query:
            self._list_mode = "documents"
        elif not self._mode_chosen:
            self._list_mode = "passages" if hits else "documents"
        self.documents_mode.setChecked(self._list_mode == "documents")
        self.passages_mode.setChecked(self._list_mode == "passages")
        if self._list_mode == "passages":
            self.passages.show_hits(hits, self._passage_status(hits))
            self.list_stack.setCurrentWidget(self.passages if hits else self.no_match)
        else:
            self.list_stack.setCurrentWidget(self.view if rows else self.no_match)

    def _passage_status(self, hits: Sequence[SearchHit]) -> str:
        t = self._ctx.t
        search = self._ctx.search
        parts: list[str] = []
        if search.indexing:
            parts.append(t("library.passages.indexing"))
        if self._semantic_state == "pending":
            parts.append(t("library.passages.searching"))
        elif self._semantic_state == "done":
            parts.append(t("library.passages.both"))
        elif search.semantic_error is not None:
            parts.append(t(search.semantic_error))
        elif hits:
            parts.append(t("library.passages.keywords"))
        return " ".join(parts)

    def set_list_mode(self, mode: str) -> None:
        self._list_mode = mode
        self._mode_chosen = True
        self._show_list(self.model.rows)

    def _search_semantic(self) -> None:
        query = self.search.text().strip()
        if not query:
            return
        started = self._ctx.search.search_async(
            query, self._on_semantic_results, PASSAGE_CANDIDATES, channel="library"
        )
        self._semantic_state = "pending" if started else "none"
        self._show_list(self.model.rows)

    def _on_semantic_results(self, results: SearchResults) -> None:
        if results.query != self.search.text().strip():
            return  # an older query
        self._passage_hits = results.hits
        self._semantic_state = "done" if results.semantic_used else "none"
        self._show_list(self.model.rows)

    def _on_search_changed(self) -> None:
        if self.search.text().strip():
            self.apply_filters()  # new passages or vectors: search again

    def open_passage(self, hit: SearchHit) -> None:
        """Show the document of a passage at its page (or unit)."""
        document = self._library.document(hit.document_id)
        if document is None:
            return
        self._show_detail(document)
        self.tabs.setCurrentWidget(self.preview)
        self.preview.show_unit(hit.unit_kind, hit.unit_ref)

    def select_document(self, document_id: int | None) -> bool:
        """Select a document of the list (clearing the filters if they hide it)."""
        if document_id is None:
            self._show_detail(None)
            return False
        row = next((i for i, d in enumerate(self.model.rows) if d.id == document_id), None)
        if row is None and any(d.id == document_id for d in self._all):
            self.clear_filters()
            row = next((i for i, d in enumerate(self.model.rows) if d.id == document_id), None)
        if row is None:
            return False
        index = self.model.index(row)
        self.view.setCurrentIndex(index)
        self.view.scrollTo(index)
        self._show_detail(self.model.rows[row])
        return True

    def clear_filters(self) -> None:
        for widget in (self.subject_filter, self.type_filter, self.chapter_filter):
            widget.blockSignals(True)
            widget.setCurrentIndex(0)
            widget.blockSignals(False)
        self.favorites_only.blockSignals(True)
        self.favorites_only.setChecked(False)
        self.favorites_only.blockSignals(False)
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self.apply_filters()

    def _on_current(self, current: QModelIndex, _previous: QModelIndex) -> None:
        if current.isValid():
            document = self.model.rows[current.row()]
            if document.id != self._current:
                self._show_detail(document)

    def _show_detail(self, document: DocumentInfo | None) -> None:
        self._current = document.id if document is not None else None
        self.detail.setVisible(document is not None)
        if document is None:
            return
        self.detail_title.setText(document.title)
        self.favorite_button.setChecked(document.favorite)
        units = self._library.units(document.id)
        stored = self._library.stored_path(document.id)
        self.preview.show_document(document, stored, units)
        self._load_annotations()
        chapters = [u.chapter for u in units if u.chapter]
        subjects = [s for s, _ in self._subjects()]
        self.metadata.show_document(document, subjects, chapters)
        self.versions.clear()
        for version in self._library.versions(document.id):
            when = version.imported_at.astimezone().strftime("%d/%m/%Y %H:%M")
            text = self._ctx.t("library.version_item", version=version.version, date=when)
            if version.id == document.id:
                text += self._ctx.t("library.version_current")
            item = QListWidgetItem(text)
            item.setData(ID_ROLE, version.id)
            self.versions.addItem(item)

    @property
    def current_document(self) -> int | None:
        return self._current

    # ------------------------------------------------------------------ annotations

    def _load_annotations(self, select: int | None = None) -> None:
        document = self._library.document(self._current) if self._current is not None else None
        is_pdf = document is not None and document.file_kind == "pdf"
        items = self._library.annotations(document.id) if is_pdf and document else []
        self.preview.set_annotations(items)
        self.annotations.show_annotations(items, pdf=is_pdf)
        if select is not None:
            self.annotations.select(select)
            self.preview.image.selected_id = select
            self.preview.image.update()

    def add_highlight(self, page: int, area: Rect) -> int | None:
        """Highlight what lies under ``area`` on ``page`` of the current PDF."""
        if self._current is None:
            return None
        try:
            stored = self._library.stored_path(self._current)
            selection = select_text(stored, page, area)
            annotation_id = self._library.add_annotation(self._current, page, selection)
        except (OSError, ValueError, KeyError, RuntimeError):
            _log.exception("Could not highlight page %d of document %s", page, self._current)
            QMessageBox.warning(
                self, self._ctx.t("screen.library"), self._ctx.t("library.annotation.failed")
            )
            return None
        self._load_annotations(select=annotation_id)
        return annotation_id

    def show_annotation(self, annotation_id: int) -> None:
        self._load_annotations(select=annotation_id)
        self.tabs.setCurrentWidget(self.annotations)

    def _go_to_annotation(self, annotation: AnnotationInfo) -> None:
        self.tabs.setCurrentWidget(self.preview)
        self.preview.show_page(annotation.page)
        self.preview.image.selected_id = annotation.id
        self.preview.image.update()

    def _save_note(self, annotation_id: int, note: str) -> None:
        self._library.update_annotation_note(annotation_id, note)
        self._load_annotations(select=annotation_id)

    def _delete_annotation(self, annotation_id: int) -> None:
        t = self._ctx.t
        if not confirm(
            self, t("library.annotation.delete"), t("library.annotation.delete_confirm")
        ):
            return
        self._library.delete_annotation(annotation_id)
        self._load_annotations()

    # ------------------------------------------------------------------ actions

    def _toggle_favorite(self) -> None:
        if self._current is None:
            return
        self._library.set_favorite(self._current, self.favorite_button.isChecked())
        self._after_change()

    def _on_saved(self, _document_id: int) -> None:
        self._after_change()

    def _after_change(self) -> None:
        current = self._current
        self.refresh()
        self.select_document(current)
        self.documents_changed.emit()

    def _on_version(self, item: QListWidgetItem) -> None:
        document_id = item.data(ID_ROLE)
        if isinstance(document_id, int) and document_id != self._current:
            self.select_document(document_id)

    def open_external(self) -> None:
        """Open a read-only copy in the default application (the original stays intact)."""
        if self._current is None:
            return
        try:
            copy = self._library.copy_for_opening(self._current)
        except OSError:
            _log.exception("Could not prepare document %s for opening", self._current)
            QMessageBox.warning(
                self, self._ctx.t("screen.library"), self._ctx.t("library.open_failed")
            )
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(copy)))

    def delete_current(self) -> None:
        if self._current is None:
            return
        document = self._library.document(self._current)
        if document is None:
            return
        t = self._ctx.t
        if not confirm(
            self, t("library.delete"), t("library.delete_confirm", title=document.title)
        ):
            return
        self._library.delete(document.id)
        self._current = None
        self.refresh()
        self.documents_changed.emit()

    # ------------------------------------------------------------------ import

    def pick_files(self) -> None:
        patterns = " ".join(f"*.{e}" for e in sorted(_extensions()))
        files, _ = QFileDialog.getOpenFileNames(
            self,
            self._ctx.t("library.import_files"),
            "",
            f"{self._ctx.t('library.filter_files')} ({patterns})",
        )
        if files:
            self.start_import([Path(f) for f in files])

    def pick_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, self._ctx.t("library.import_folder"))
        if folder:
            self.start_import([Path(folder)])

    def open_moodle(self) -> bool:
        """« Importer depuis Moodle »: choose the courses, then synchronise them."""
        if self.importing:
            self._show_message(self._ctx.t("library.import_busy"))
            return False
        dialog = self.ask_moodle(self._ctx, self)
        if dialog is None or dialog.client is None:
            return False
        return self.start_moodle(dialog.client, dialog.chosen, dialog.state)

    def start_moodle(self, client: MoodleClient, courses: list[Course], state: MoodleState) -> bool:
        if self.importing:
            self._show_message(self._ctx.t("library.import_busy"))
            return False
        services = self._ctx.services
        paths = services.paths
        max_bytes = self._library.limits.max_file_bytes  # the limit set in the settings
        report = ImportReport()
        handle = services.tasks.submit(
            self._ctx.t("library.import_task"),  # same title: search and screens follow it
            lambda task: synchronise(
                client,
                courses,
                self._library,
                state,
                paths.moodle_state_file,
                paths.moodle_download_dir,
                max_bytes,
                report,
                task,
            ),
        )
        self._follow((handle, report))
        return True

    def start_import(self, paths: list[Path]) -> bool:
        if self.importing:
            self._show_message(self._ctx.t("library.import_busy"))
            return False
        handle_report = self._library.start_import(
            self._ctx.services.tasks, paths, self._ctx.t("library.import_task")
        )
        self._follow(handle_report)
        return True

    @property
    def importing(self) -> bool:
        return self._import is not None and self._import[0].state not in FINAL_STATES

    def _follow(self, handle_report: tuple[TaskHandle[ImportReport], ImportReport]) -> None:
        self._import = handle_report
        self.progress_card.setVisible(True)
        self.cancel_button.setVisible(True)
        self.close_report_button.setVisible(False)
        self.report_details.setVisible(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.import_files_button.setEnabled(False)
        self.import_folder_button.setEnabled(False)
        self.moodle_button.setEnabled(False)
        self._poll_import()
        self._timer.start()

    def cancel_import(self) -> None:
        if self._import is not None:
            self._import[0].cancel()
            self.cancel_button.setEnabled(False)

    def _poll_import(self) -> None:
        if self._import is None:
            self._timer.stop()
            return
        handle, report = self._import
        fraction, name = handle.progress
        done = len(report.results)
        self.progress_bar.setValue(round((fraction or 0.0) * 100))
        self.progress_label.setText(
            self._ctx.t("library.importing", done=done, total=max(report.total, done), name=name)
        )
        if handle.state in FINAL_STATES:
            self._timer.stop()
            self._finish_import(handle.state, report)

    def _finish_import(self, state: TaskState, report: ImportReport) -> None:
        t = self._ctx.t
        self.import_files_button.setEnabled(True)
        self.import_folder_button.setEnabled(True)
        self.moodle_button.setEnabled(True)
        self.cancel_button.setVisible(False)
        self.cancel_button.setEnabled(True)
        self.close_report_button.setVisible(True)
        self.progress_bar.setVisible(False)
        imported = report.count(Outcome.IMPORTED) + report.count(Outcome.NEW_VERSION)
        summary = t(
            "library.report",
            imported=imported,
            duplicates=report.count(Outcome.DUPLICATE),
            problems=report.count(Outcome.REJECTED) + report.count(Outcome.FAILED),
        )
        if state is TaskState.CANCELLED:
            summary = t("library.report_cancelled", summary=summary)
        elif state is TaskState.FAILED:
            summary = t("library.report_failed")
        self.progress_label.setText(summary)
        details = [
            t(r.message_key, **r.params)
            for r in report.results
            if r.outcome in (Outcome.REJECTED, Outcome.FAILED) and r.message_key
        ]
        self.report_details.setText("\n".join(details))
        self.report_details.setVisible(bool(details))
        last = next(
            (r.document_id for r in reversed(report.results) if r.document_id is not None), None
        )
        self.refresh()
        if last is not None:
            self.select_document(last)
        self.documents_changed.emit()

    def _close_report(self) -> None:
        self.progress_card.setVisible(False)
        self._import = None

    def _show_message(self, text: str) -> None:
        self.progress_card.setVisible(True)
        self.progress_bar.setVisible(False)
        self.cancel_button.setVisible(self.importing)
        self.progress_label.setText(text)

    def _on_settings_changed(self, _old: Settings, new: Settings) -> None:
        self._library.limits = import_limits(new)

    # ------------------------------------------------------------------ drag and drop

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if any(url.isLocalFile() for url in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        paths = [Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile()]
        if paths:
            event.acceptProposedAction()
            self.start_import(paths)


def _extensions() -> frozenset[str]:
    from aerostudy.documents.checks import KNOWN_EXTENSIONS

    return frozenset(e.lstrip(".") for e in KNOWN_EXTENSIONS)
