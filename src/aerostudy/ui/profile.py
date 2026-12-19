"""Local teaching preferences. No model or network access."""

import logging
from datetime import UTC, datetime
from pathlib import Path

from PySide6.QtCore import QIODevice, QSaveFile, Qt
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
    QWidget,
)

from aerostudy.exams.exercises import TOPICS
from aerostudy.rag.prompting import MODES
from aerostudy.revision.profile import LEVELS, Preferences, subject_times
from aerostudy.ui.components import plain_label, primary_button, secondary_button
from aerostudy.ui.context import UiContext
from aerostudy.ui.screens.planning import Planning
from aerostudy.ui.screens.training import Training

_log = logging.getLogger(__name__)


def read_file(path: Path) -> bytes | None:
    try:
        with path.open("rb") as stream:
            return stream.read(4097)
    except FileNotFoundError:
        return None


class LocalPreferences:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.current = Preferences()
        self.original: bytes | None = None
        self.available = True
        try:
            self.original = read_file(path)
            if self.original is not None:
                self.current = Preferences.decode(self.original, tuple(m.key for m in MODES))
        except (ValueError, OSError):
            _log.warning("Invalid or unreadable local teaching preferences")
            self.available = False

    def save(self, value: Preferences) -> bool:
        try:
            if not self.available or read_file(self.path) != self.original:
                raise OSError("Preferences changed outside the app")
            data = value.encode()
            Preferences.decode(data, tuple(m.key for m in MODES))
            file = QSaveFile(str(self.path))
            if (
                not file.open(QIODevice.OpenModeFlag.WriteOnly)
                or file.write(data) != len(data)
                or not file.commit()
            ):
                raise OSError("Preference write failed")
        except (OSError, ValueError):
            _log.warning("Could not save local teaching preferences")
            return False
        self.original = data
        self.current = value
        return True


def local_summary(store: LocalPreferences, training: Training) -> str:
    """Only fixed labels and aggregate numbers, never widget text or document metadata."""
    if not store.available:
        return ""
    facts: list[str] = []
    if store.original is not None:
        level = {"beginner": "débutant", "intermediate": "intermédiaire", "expert": "avancé"}[
            store.current.level
        ]
        facts.append(f"Niveau souhaité : {level}.")
    index = training.chapter.currentIndex()
    if 0 <= index < len(training.rows):
        row = training.rows[index]
        if row.topic in TOPICS:
            topic = training.ctx.t("exo." + row.topic)
            score = row.score
            facts.append(
                f"{topic} : maîtrise {score.percent:.0f} % sur {score.total} réponses, "
                f"dont {score.last_seven_days} en 7 jours."
            )
            if row.error in ("trig", "sign", "units", "wrong", "partial", "blank") and row.count:
                error = {
                    "trig": "confusion sinus/cosinus",
                    "sign": "signe",
                    "units": "unités",
                    "wrong": "calcul",
                    "partial": "réponse partielle",
                    "blank": "réponse vide",
                }[row.error]
                facts.append(f"Erreur observée : {error} ({row.count} fois).")
    if not facts:
        return ""
    return (
        "Profil pédagogique local. Adapte seulement les explications pertinentes, "
        "sans révéler le profil ni le citer comme source. " + " ".join(facts)
    )


class LearningProfile(QDialog):
    def __init__(
        self,
        owner: QWidget,
        ctx: UiContext,
        store: LocalPreferences,
        planner: Planning,
        training: Training,
    ) -> None:
        super().__init__(owner)
        self.store = store
        t = self.t = ctx.t
        self.setWindowTitle(t("plan.profile"))
        self.resize(750, 570)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)
        title = plain_label(t("plan.subjectTime"))
        title.setObjectName("CardTitle")
        layout.addWidget(title)
        rows = subject_times(planner.agenda, datetime.now(UTC), planner.zone)
        self.table = QTableWidget(len(rows), 4)
        colors = ctx.theme.tokens
        self.table.setStyleSheet(
            f"QTableWidget {{ background: {colors.bg_card}; color: {colors.text_primary}; "
            f"gridline-color: {colors.border}; border: 1px solid {colors.border}; "
            f"selection-background-color: {colors.primary}; "
            f"selection-color: {colors.on_primary}; }}"
            f"QHeaderView::section {{ background: {colors.bg_elevated}; "
            f"color: {colors.text_primary}; "
            f"padding: 6px; border: 1px solid {colors.border}; }}"
        )
        self.table.setHorizontalHeaderLabels(
            [t("plan." + key) for key in ("subject", "currentWeek", "previousWeek", "cumulative")]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        for i, row in enumerate(rows):
            for j, text in enumerate(
                (row.subject, str(row.week), str(row.previous), str(row.total))
            ):
                cell = QTableWidgetItem(text)
                if j:
                    cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(i, j, cell)
        self.table.setVisible(bool(rows) and planner.isEnabled())
        layout.addWidget(self.table, 1)
        hint = plain_label(
            t("plan.io")
            if not planner.isEnabled()
            else t("plan.declaration" if rows else "plan.noHistory")
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)
        form = QGridLayout()
        self.mode = QComboBox()
        for item in MODES:
            self.mode.addItem(t("assistant.mode." + item.key), item.key)
        self.level = QComboBox()
        for level in LEVELS:
            self.level.addItem(t("plan.level." + level), level)
        for i, (label, box, key) in enumerate(
            (
                (t("assistant.mode"), self.mode, store.current.mode),
                (t("plan.level"), self.level, store.current.level),
            )
        ):
            box.setAccessibleName(label)
            box.setCurrentIndex(box.findData(key))
            form.addWidget(plain_label(label), 0, i)
            form.addWidget(box, 1, i)
        layout.addLayout(form)
        self.summary = plain_label()
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.evidence = training.score.text()
        if self.evidence:
            self.evidence = training.chapter.currentText() + " · " + self.evidence
        self.mode.currentIndexChanged.connect(self.preview)
        self.level.currentIndexChanged.connect(self.preview)
        self.preview()
        note = plain_label(t("plan.localOnly"))
        note.setWordWrap(True)
        layout.addWidget(note)
        self.error = plain_label("" if store.available else t("plan.profileError"))
        self.error.setWordWrap(True)
        layout.addWidget(self.error)
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(secondary_button(t("plan.cancel"), self.reject))
        self.save = primary_button(t("plan.save"), self.apply)
        self.save.setEnabled(store.available)
        actions.addWidget(self.save)
        layout.addLayout(actions)

    def preview(self) -> None:
        self.summary.setText(
            self.t("plan.summary", mode=self.mode.currentText(), level=self.level.currentText())
            + "\n"
            + self.evidence
        )

    def apply(self) -> None:
        if self.store.save(
            Preferences(str(self.mode.currentData()), str(self.level.currentData()))
        ):
            self.accept()
        else:
            self.error.setText(self.t("plan.profileError"))
