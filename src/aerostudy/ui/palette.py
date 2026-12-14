"""Command palette (Ctrl+K) and shortcut help (F1).

The palette only lists things that work now: existing screens and real commands. Settings
join it with the settings screen (lot C), documents and cards with their modules.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QKeyEvent, QKeySequence
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from aerostudy.ui.theme import make_icon

if TYPE_CHECKING:
    from aerostudy.ui.context import UiContext


@dataclass(frozen=True)
class Command:
    command_id: str
    label: str
    run: Callable[[], object]
    icon: str = "search"
    keywords: str = ""
    shortcut: str = ""  # current sequence, shown on the right


def fold(text: str) -> str:
    """Case- and accent-insensitive form: « Thème » matches « theme »."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def search(commands: Sequence[Command], query: str) -> list[Command]:
    """Commands containing every word of ``query`` (label or keywords). Ranking: more words
    found in the label first, then labels starting with the first word, then list order."""
    words = fold(query).split()
    if not words:
        return list(commands)
    found: list[tuple[tuple[int, int, int], Command]] = []
    for order, command in enumerate(commands):
        label = fold(command.label)
        haystack = f"{label} {fold(command.keywords)}"
        if all(word in haystack for word in words):
            outside_label = sum(word not in label for word in words)
            start = 0 if label.startswith(words[0]) else 1
            found.append(((outside_label, start, order), command))
    return [command for _rank, command in sorted(found, key=lambda x: x[0])]


class CommandPalette(QDialog):
    def __init__(self, ctx: UiContext, commands: Sequence[Command], parent: QWidget) -> None:
        super().__init__(parent, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self._ctx = ctx
        self.commands = list(commands)
        self.setObjectName("Palette")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setModal(True)
        self.setFixedWidth(560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        self.input = QLineEdit()
        self.input.setObjectName("PaletteInput")
        self.input.setPlaceholderText(ctx.t("palette.placeholder"))
        self.input.setAccessibleName(ctx.t("palette.placeholder"))
        self.input.addAction(
            make_icon("search", ctx.theme.tokens.text_secondary),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self.list = QListWidget()
        self.list.setObjectName("PaletteList")
        self.list.setUniformItemSizes(True)
        self.empty = QLabel(ctx.t("palette.no_result"))
        self.empty.setObjectName("Secondary")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.input)
        layout.addWidget(self.list)
        layout.addWidget(self.empty)
        self.input.textChanged.connect(self.refresh)
        self.input.installEventFilter(self)
        self.list.itemActivated.connect(self._activate_item)
        self.refresh("")

    def refresh(self, query: str) -> None:
        self.list.clear()
        color = self._ctx.theme.tokens.text_secondary
        for command in search(self.commands, query):
            text = f"{command.label}\t{command.shortcut}" if command.shortcut else command.label
            item = QListWidgetItem(make_icon(command.icon, color), text.replace("\t", "    "))
            item.setData(Qt.ItemDataRole.UserRole, command.command_id)
            item.setToolTip(command.shortcut)
            self.list.addItem(item)
        has_results = self.list.count() > 0
        self.list.setVisible(has_results)
        self.empty.setVisible(not has_results)
        if has_results:
            self.list.setCurrentRow(0)
        rows = min(self.list.count(), 8)
        self.list.setFixedHeight(max(rows, 1) * 38 + 4)
        self.adjustSize()

    def results(self) -> list[str]:
        return [
            str(self.list.item(i).data(Qt.ItemDataRole.UserRole)) for i in range(self.list.count())
        ]

    def run_current(self) -> bool:
        if self.list.currentRow() < 0:
            return False
        self._activate_item(self.list.currentItem())
        return True

    def _activate_item(self, item: QListWidgetItem) -> None:
        command_id = item.data(Qt.ItemDataRole.UserRole)
        command = next(c for c in self.commands if c.command_id == command_id)
        self.accept()
        command.run()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt override
        if (
            watched is self.input
            and isinstance(event, QKeyEvent)
            and event.type() == QEvent.Type.KeyPress
        ):
            key = event.key()
            if key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
                step = 1 if key == Qt.Key.Key_Down else -1
                count = self.list.count()
                if count:
                    self.list.setCurrentRow((self.list.currentRow() + step) % count)
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.run_current()
                return True
        return False

    def open_centered(self) -> None:
        parent = self.parentWidget()
        if parent is not None:
            top_left = parent.mapToGlobal(parent.rect().topLeft())
            self.move(top_left.x() + (parent.width() - self.width()) // 2, top_left.y() + 96)
        self.input.setFocus()
        self.open()


class ShortcutHelp(QDialog):
    """F1: the shortcuts that work now, with their current keys."""

    def __init__(self, ctx: UiContext, rows: Sequence[tuple[str, str]], parent: QWidget) -> None:
        super().__init__(parent)
        self.setWindowTitle(ctx.t("shortcut.help"))
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        title = QLabel(ctx.t("shortcut.help"))
        title.setObjectName("CardTitle")
        layout.addWidget(title)
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(8)
        self.rows = list(rows)
        for row, (label, sequence) in enumerate(self.rows):
            grid.addWidget(QLabel(label), row, 0)
            keys = QLabel(QKeySequence(sequence).toString(QKeySequence.SequenceFormat.NativeText))
            keys.setObjectName("Kbd")
            grid.addWidget(keys, row, 1, Qt.AlignmentFlag.AlignRight)
        layout.addLayout(grid)
        note = QLabel(ctx.t("shortcut.help_note"))
        note.setObjectName("Caption")
        note.setWordWrap(True)
        layout.addWidget(note)
