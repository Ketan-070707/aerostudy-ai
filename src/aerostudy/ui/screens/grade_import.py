"""Column mapping and transactional preview for local grade files."""

from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from aerostudy.grades.book import Book, Entry
from aerostudy.grades.imports import Sheet, convert
from aerostudy.grades.rules import GradeError, Rules
from aerostudy.ui.components import plain_label, primary_button, secondary_button
from aerostudy.ui.context import UiContext


def table(ctx: UiContext, fields: list[str]) -> QTableWidget:
    grid = QTableWidget(0, len(fields))
    grid.setHorizontalHeaderLabels([ctx.t("grades." + key) for key in fields])
    grid.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    grid.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    grid.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    grid.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    grid.verticalHeader().hide()
    grid.setAlternatingRowColors(True)
    return grid


def fill(grid: QTableWidget, rows: list[list[str]]) -> None:
    grid.setRowCount(0)
    grid.setRowCount(len(rows))
    for i, values in enumerate(rows):
        for j, text in enumerate(values):
            cell = QTableWidgetItem(text)
            cell.setToolTip(text)
            grid.setItem(i, j, cell)


def entry_rows(ctx: UiContext, book: Book) -> list[list[str]]:
    return [
        [
            e.day.isoformat() if e.day else "—",
            e.label,
            code or ctx.t("grades.unknown"),
            e.kind,
            str(e.score) if e.score is not None else "—",
            ctx.t("grades." + e.status),
        ]
        for e, code in zip(book.entries, book.report().assignments, strict=True)
    ]


FIELDS = ["day", "label", "subject", "kind", "mark", "state"]
ALIASES = [
    ("libelle", "libellé", "label", "matière", "subject", "code", "title"),
    ("type", "kind", "épreuve"),
    ("note", "mark", "score", "note /20"),
    ("date", "day"),
    ("statut", "state", "status"),
]


class ImportDialog(QDialog):
    def __init__(self, ctx: UiContext, sheet: Sheet, rules: Rules):
        super().__init__()
        self.ctx = ctx
        self.sheet = sheet
        self.rules = rules
        self.entries: list[Entry] = []
        self.columns: list[QComboBox] = []
        t = ctx.t
        self.setWindowTitle(t("grades.import"))
        self.resize(880, 550)
        root = QVBoxLayout(self)
        help_text = plain_label(t("grades.help"))
        help_text.setWordWrap(True)
        root.addWidget(help_text)
        mapping = QGridLayout()
        root.addLayout(mapping)
        for j, key in enumerate(("label", "kind", "mark", "day", "state")):
            box = QComboBox()
            box.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            box.addItem(t("grades.ignored"))
            for i, header in enumerate(sheet.headers):
                box.addItem(f"{i + 1} · {header}", i)
                if header.strip().lower() in ALIASES[j] and box.currentIndex() == 0:
                    box.setCurrentIndex(i + 1)
            self.columns.append(box)
            mapping.addWidget(plain_label(t("grades." + key)), 0, j)
            mapping.addWidget(box, 1, j)
            box.currentIndexChanged.connect(self.invalidate)
        self.grid = table(ctx, FIELDS)
        root.addWidget(self.grid)
        self.note = plain_label()
        root.addWidget(self.note)
        controls = QHBoxLayout()
        root.addLayout(controls)
        controls.addWidget(secondary_button(t("grades.cancel"), self.reject))
        controls.addWidget(secondary_button(t("grades.preview"), self.preview))
        self.commit = primary_button(t("grades.accept", n=len(sheet.rows)), self.accept)
        controls.addWidget(self.commit)
        self.preview()

    def invalidate(self) -> None:
        self.entries = []
        self.commit.setEnabled(False)
        self.grid.setRowCount(0)
        self.note.clear()

    def preview(self) -> None:
        self.invalidate()
        try:
            self.entries = convert(self.sheet, [b.currentData() for b in self.columns], self.rules)
            book = Book(self.rules, self.entries)
            fill(self.grid, entry_rows(self.ctx, book))
            result = book.report()
            self.note.setText(
                self.ctx.t(
                    "grades.info",
                    credits=f"{result.credits:g}",
                    unknown=result.assignments.count(None),
                )
            )
            self.commit.setEnabled(True)
        except GradeError as exc:
            self.note.setText(self.ctx.t(exc.message_key, **exc.params))
