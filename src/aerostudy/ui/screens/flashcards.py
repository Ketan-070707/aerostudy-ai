"""Deck selection and keyboard-driven review."""

import logging
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import cast

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QPixmap, QShortcut, QShowEvent
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from aerostudy.core.errors import DatabaseError
from aerostudy.database.models import FlashCard
from aerostudy.flashcards.service import Flashcards
from aerostudy.revision.recall import deck_mastery
from aerostudy.ui.components import Card, primary_button, secondary_button, text_field
from aerostudy.ui.context import UiContext
from aerostudy.ui.math_view import MathViewLike, make_math_view, math_available
from aerostudy.ui.screens.card_transfer import TransferDialog

KINDS = ("basic", "cloze", "formula", "image")


def _label() -> QLabel:
    label = QLabel()
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setObjectName("ScreenTitle")
    return label


class FlashcardsScreen(QWidget):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.store = Flashcards(ctx.services.database.db)
        self.deck_ids: list[int] = []
        self.current: FlashCard | None = None
        self.math: QWidget | None = None
        self.completed = 0
        t = ctx.t
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        left = Card(t("flash.decks"))
        left.setMaximumWidth(280)
        layout.addWidget(left, 1)
        self.decks = QListWidget()
        self.decks.setObjectName("PaletteList")
        self.decks.setWordWrap(True)
        self.decks.currentRowChanged.connect(self.start)
        left.body.addWidget(self.decks, 1)
        self.retention = QLabel()
        left.body.addWidget(self.retention)
        self.history = secondary_button(t("flash.history"), self.show_history)
        left.body.addWidget(self.history)
        self.add = secondary_button(t("flash.add"), partial(self.open_editor, False))
        left.body.addWidget(self.add)
        self.transfer = secondary_button(t("flash.transfer"), self.open_transfer)
        left.body.addWidget(self.transfer)
        left.body.addWidget(primary_button(t("flash.create"), partial(self.open_editor, True)))
        right = Card()
        layout.addWidget(right, 3)
        self.session = QLabel()
        self.session.setObjectName("CardTitle")
        right.body.addWidget(self.session)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(8)
        self.progress.setProperty("tone", "success")
        right.body.addWidget(self.progress)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        panel = QWidget()
        self.body = QVBoxLayout(panel)
        self.body.setContentsMargins(26, 32, 26, 32)
        self.body.setSpacing(18)
        self.body.addWidget(QLabel(t("flash.question")))
        self.question = _label()
        self.body.addWidget(self.question)
        self.citation = QLabel()
        self.citation.setTextFormat(Qt.TextFormat.PlainText)
        self.citation.setWordWrap(True)
        self.citation.setObjectName("Secondary")
        self.body.addWidget(self.citation)
        self.picture = QLabel()
        self.body.addWidget(self.picture)
        self.caption = QLabel(t("flash.answer"))
        self.caption.setProperty("tone", "success")
        self.body.addWidget(self.caption)
        self.answer = _label()
        self.body.addWidget(self.answer)
        self.body.addStretch()
        scroll.setWidget(panel)
        right.body.addWidget(scroll, 1)
        self.reveal = primary_button(t("flash.reveal"), self.flip)
        right.body.addWidget(self.reveal)
        row = QHBoxLayout()
        self.ratings = [
            secondary_button(f"{i} · " + t(f"flash.r{i}"), partial(self.rate, i))
            for i in range(1, 5)
        ]
        for button in self.ratings:
            row.addWidget(button)
        right.body.addLayout(row)
        for key, action in zip(
            ("Space", "1", "2", "3", "4"),
            (self.flip, *(partial(self.rate, i) for i in range(1, 5))),
            strict=True,
        ):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setAutoRepeat(False)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(action)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(15000)

    def header_texts(self) -> tuple[str, str]:
        return self.ctx.t("flash.title"), self.ctx.t("flash.sub")

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802
        super().showEvent(event)
        self.reload(self.selected())
        self.setFocus()

    def poll(self) -> None:
        if self.isVisible() and self.current is None and self.selected() is not None:
            self.reload(self.selected())

    def selected(self) -> int | None:
        row = self.decks.currentRow()
        return self.deck_ids[row] if row >= 0 else None

    def reload(self, selected: int | None = None, *, resume: bool = False) -> None:
        decks = self.store.decks()
        self.deck_ids = [d.id for d in decks]
        self.decks.blockSignals(True)
        self.decks.clear()
        now = datetime.now(UTC)
        counts = self.store.due_counts(now)
        for deck in decks:
            count = counts.get(deck.id, 0)
            self.decks.addItem(
                f"{deck.subject} · {deck.chapter}\n" + self.ctx.t("flash.due", count=count)
            )
        self.decks.setCurrentRow(self.deck_ids.index(selected) if selected in self.deck_ids else 0)
        self.decks.blockSignals(False)
        if not resume:
            self.completed = 0
        self.show_card()

    def start(self) -> None:
        self.completed = 0
        self.show_card()

    def show_card(self) -> None:
        deck = self.selected()
        now = datetime.now(UTC)
        t = self.ctx.t
        self.current = self.store.next_due(deck, now) if deck else None
        stats = self.store.stats(now, deck)
        self.add.setEnabled(deck is not None)
        self.transfer.setEnabled(deck is not None)
        self.history.setEnabled(deck is not None)
        value = "—" if stats.retention is None else f"{stats.retention:.0f} %"
        self.retention.setText(t("flash.stats", value=value))
        self.retention.setToolTip(t("flash.explain"))
        total = self.completed + stats.due
        self.session.setText(
            t("flash.progress", index=self.completed + 1, total=total)
            if self.current
            else t("flash.due", count=0)
        )
        self.progress.setRange(0, max(total, 1))
        self.progress.setValue(self.completed + int(self.current is not None))
        self.caption.hide()
        self.citation.hide()
        self.answer.hide()
        self.answer.clear()
        if self.math is not None:
            self.math.hide()
        self.picture.clear()
        self.picture.hide()
        for button in self.ratings:
            button.setEnabled(False)
        self.reveal.setVisible(self.current is not None)
        self.reveal.setEnabled(self.current is not None)
        if not self.current:
            self.question.setText(t("flash.done" if deck else "flash.empty"))
            return
        self.question.setText(self.current.front)
        if self.current.image:
            pix = QPixmap()
            if pix.loadFromData(self.current.image):
                self.picture.setPixmap(
                    pix.scaled(
                        440,
                        220,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
                self.picture.show()

    def flip(self) -> None:
        if not self.current or not self.reveal.isEnabled():
            return
        self.caption.show()
        if self.current.source:
            self.citation.setText(self.ctx.t("flash.source", name=self.current.source))
            self.citation.show()
        self.reveal.hide()
        self.reveal.setEnabled(False)
        self.setFocus()
        if self.current.kind == "formula" and math_available():
            if self.math is None:
                self.math = make_math_view(self)
                self.body.insertWidget(self.body.count() - 1, self.math)
            self.math.show()
            cast("MathViewLike", self.math).show_answer(
                "$$" + self.current.back + "$$", self.ctx.theme.tokens
            )
        else:
            self.answer.setText(self.current.back)
            self.answer.show()
        for button in self.ratings:
            button.setEnabled(True)

    def rate(self, rating: int) -> None:
        if self.current is None or self.reveal.isEnabled():
            return
        try:
            self.store.review(self.current.id, rating, datetime.now(UTC))
            self.completed += 1
        except (DatabaseError, ValueError):
            QMessageBox.warning(self, self.ctx.t("flash.title"), self.ctx.t("flash.error"))
        self.reload(self.selected(), resume=True)
        self.setFocus()

    def open_transfer(self) -> None:
        deck = self.selected()
        if deck is None:
            return
        dialog = TransferDialog(self.ctx, self.store, deck, self)
        if dialog.exec():
            self.reload(deck)
        dialog.deleteLater()

    def show_history(self) -> None:
        deck = self.selected()
        if deck is None:
            return
        dialog = self.history_dialog(deck)
        dialog.exec()
        dialog.deleteLater()

    def history_dialog(self, deck: int) -> QDialog:
        t = self.ctx.t
        dialog = QDialog(self)
        dialog.setWindowTitle(t("flash.history"))
        dialog.resize(510, 420)
        box = QVBoxLayout(dialog)
        report = deck_mastery(self.ctx.services.database.db, deck, datetime.now(UTC))
        message = t("flash.no_mastery")
        if report:
            message = t(
                "flash.mastery",
                percent=f"{report.percent:.0f}",
                total=report.total,
                recent=report.last_seven_days,
            )
        summary = QLabel(message)
        summary.setWordWrap(True)
        summary.setObjectName("CardTitle")
        box.addWidget(summary)
        note = QLabel(t("flash.explain"))
        note.setWordWrap(True)
        box.addWidget(note)
        entries = QListWidget()
        entries.setObjectName("PaletteList")
        box.addWidget(entries)
        for review in self.store.history(deck):
            local = review.reviewed.replace(tzinfo=UTC).astimezone()
            entries.addItem(f"{local:%d/%m/%Y %H:%M} · " + t(f"flash.r{review.rating}"))
        return dialog

    def open_editor(self, new_deck: bool) -> None:
        t = self.ctx.t
        dialog = QDialog(self)
        dialog.setWindowTitle(t("flash.create" if new_deck else "flash.add"))
        form = QFormLayout(dialog)
        subject = text_field()
        chapter = text_field()
        kind = QComboBox()
        front = QPlainTextEdit()
        back = QPlainTextEdit()
        for field in (front, back):
            field.setObjectName("PreviewText")
        image: bytes | None = None

        def choose() -> None:
            nonlocal image
            path, _ = QFileDialog.getOpenFileName(
                dialog, t("flash.pick"), "", "PNG / JPEG (*.png *.jpg *.jpeg)"
            )
            if not path:
                return
            try:
                with Path(path).open("rb") as file:
                    data = file.read(5_000_001)
                if len(data) <= 5_000_000 and QPixmap().loadFromData(data):
                    image = data
                    pick.setText(Path(path).name)
                    return
            except OSError:
                logging.getLogger(__name__).warning("Flashcard image cannot be read")
            QMessageBox.warning(dialog, t("flash.image"), t("flash.invalid"))

        pick = secondary_button(t("flash.pick"), choose)
        if new_deck:
            form.addRow(t("library.field.subject"), subject)
            form.addRow(t("library.field.chapter"), chapter)
        else:
            kind.addItems([t("flash." + key) for key in KINDS])
            form.addRow(kind)
            form.addRow(t("flash.question"), front)
            form.addRow(pick)
            pick.hide()

            def update_picker(index: int) -> None:
                pick.setVisible(KINDS[index] == "image")

            kind.currentIndexChanged.connect(update_picker)
            form.addRow(t("flash.answer"), back)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        while dialog.exec():
            try:
                deck = self.selected()
                if new_deck:
                    deck = self.store.deck(subject.text(), chapter.text())
                elif deck is not None:
                    key = KINDS[kind.currentIndex()]
                    self.store.add(
                        deck,
                        key,
                        front.toPlainText(),
                        back.toPlainText(),
                        datetime.now(UTC),
                        image if key == "image" else None,
                    )
                self.reload(deck)
                break
            except ValueError:
                QMessageBox.warning(self, dialog.windowTitle(), t("flash.invalid"))
            except DatabaseError:
                QMessageBox.warning(self, dialog.windowTitle(), t("flash.error"))
        dialog.deleteLater()
