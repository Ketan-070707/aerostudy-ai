"""Grade entry, indicative averages, simulations and rule exchange."""

from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.grades.book import STATES, Book, Entry, Store, atomic, progress, required
from aerostudy.grades.engine import parse_score
from aerostudy.grades.imports import Sheet, read_sheet
from aerostudy.grades.rules import GradeError, Rules, ipsa_s1
from aerostudy.ui.components import plain_label, primary_button, secondary_button, text_field
from aerostudy.ui.context import UiContext
from aerostudy.ui.science import SciencePlot
from aerostudy.ui.screens.grade_import import FIELDS, ImportDialog, entry_rows, fill, table
from aerostudy.ui.screens.score_input import ScoreInput


def combo() -> QComboBox:
    box = QComboBox()
    box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    box.setMinimumContentsLength(6)
    return box


class GradesScreen(QWidget):
    def __init__(self, ctx: UiContext):
        super().__init__()
        self.ctx = ctx
        self.store = Store(ctx.services.paths.data_dir / "grades.json")
        self.job: TaskHandle[Sheet] | None = None
        self.editing: int | None = None
        self.book = Book(ipsa_s1(), [])
        t = ctx.t
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.name = plain_label()
        self.name.setWordWrap(True)
        root.addWidget(self.name)
        metrics = QHBoxLayout()
        self.mean = plain_label()
        self.mean.setObjectName("ScreenTitle")
        self.future = plain_label()
        self.future.setObjectName("CardTitle")
        self.attendance = plain_label()
        for w in (self.mean, self.future, self.attendance):
            w.setWordWrap(True)
            metrics.addWidget(w, 1)
        root.addLayout(metrics)
        self.info = plain_label()
        root.addWidget(self.info)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs)
        self.note = plain_label()
        self.note.setWordWrap(True)
        root.addWidget(self.note)
        self.build_entry()
        summary = self.page("summary")
        self.means = table(
            ctx, ["unit", "subject", "weight", "current_label", "projected_label", "state"]
        )
        header = self.means.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setMinimumSectionSize(92)
        summary.addWidget(self.means)
        self.build_simulator()
        graph = self.page("progress")
        self.chart_subject = combo()
        graph.addWidget(self.chart_subject)
        self.chart_subject.currentIndexChanged.connect(self.draw)
        self.caption = plain_label()
        self.caption.setWordWrap(True)
        graph.addWidget(self.caption)
        self.plot = SciencePlot(ctx.theme, t("grades.ordinal"), t("grades.mark"))
        self.plot.curve.setSymbol("o")
        self.plot.curve.setSymbolSize(7)
        graph.addWidget(self.plot, 1)
        graph.addStretch(0)
        self.build_rules()
        self.tabs.currentChanged.connect(self.draw)
        ctx.events.task_finished.connect(self.finished)
        ctx.theme.changed.connect(self.colors)
        self.colors()
        try:
            self.book = self.store.load()
        except (OSError, GradeError):
            self.tabs.setEnabled(False)
            self.note.setText(t("grades.io"))
            return
        self.load_rules()
        self.refresh()

    def colors(self) -> None:
        t = self.ctx.theme.tokens
        self.tabs.setStyleSheet(
            f"QTableWidget, QPlainTextEdit {{background:{t.bg_card};color:{t.text_primary};"
            f"alternate-background-color:{t.bg_elevated};gridline-color:{t.border};"
            f"selection-background-color:{t.bg_hover};selection-color:{t.text_primary}}}"
            f"QHeaderView::section {{background:{t.bg_elevated};color:{t.text_primary};"
            "padding:6px;border:0}"
        )

    def header_texts(self) -> tuple[str, str]:
        return self.ctx.t("grades.title"), self.ctx.t("grades.sub")

    def page(self, key: str) -> QVBoxLayout:
        page = QWidget()
        self.tabs.addTab(page, self.ctx.t("grades." + key))
        return QVBoxLayout(page)

    def build_entry(self) -> None:
        t = self.ctx.t
        layout = self.page("entry")
        form = QGridLayout()
        layout.addLayout(form)
        self.subject = combo()
        self.label = text_field(t("grades.label"))
        self.kind = combo()
        self.score = text_field("0 - 20")
        self.day = text_field(t("grades.date_hint"))
        self.day.setText(date.today().strftime("%d/%m/%Y"))
        self.state = combo()
        for status in STATES:
            self.state.addItem(t("grades." + status), status)
        self.state.currentIndexChanged.connect(self.state_changed)
        self.subject.currentTextChanged.connect(self.subject.setToolTip)
        for i, (field, widget) in enumerate(
            zip(
                ("subject", "kind", "label", "mark", "day", "state"),
                (self.subject, self.kind, self.label, self.score, self.day, self.state),
                strict=True,
            )
        ):
            form.addWidget(plain_label(t("grades." + field)), 0, i)
            form.addWidget(widget, 1, i)
            form.setColumnStretch(i, (3, 2, 2, 1, 2, 2)[i])
        buttons = QHBoxLayout()
        self.add = primary_button(t("grades.add"), self.submit)
        self.cancel = secondary_button(t("grades.cancel"), self.reset)
        self.cancel.hide()
        self.edit = secondary_button(t("grades.edit"), self.modify)
        self.remove = secondary_button(t("grades.remove"), self.delete)
        self.pick = secondary_button(t("grades.import"), self.choose)
        for b in (self.add, self.cancel, self.edit, self.remove, self.pick):
            buttons.addWidget(b)
        layout.addLayout(buttons)
        self.grid = table(self.ctx, FIELDS)
        self.grid.cellDoubleClicked.connect(self.modify)
        self.grid.itemSelectionChanged.connect(self.selection)
        self.grid.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(self.menu)
        layout.addWidget(self.grid)

    def menu(self) -> None:
        if self.grid.currentRow() < 0:
            return
        popup = QMenu(self)
        popup.addAction(self.ctx.t("grades.edit"), self.modify)
        popup.addAction(self.ctx.t("grades.remove"), self.delete)
        popup.exec(self.cursor().pos())
        popup.deleteLater()

    def state_changed(self) -> None:
        self.score.setEnabled(self.state.currentData() in STATES[:2])

    def selection(self) -> None:
        for b in (self.edit, self.remove):
            b.setEnabled(self.grid.currentRow() >= 0 and self.editing is None)

    def reset(self) -> None:
        self.editing = None
        self.cancel.hide()
        self.add.setText(self.ctx.t("grades.add"))
        self.score.clear()
        self.label.clear()
        self.day.setText(date.today().strftime("%d/%m/%Y"))
        self.state.setCurrentIndex(0)
        self.selection()

    def modify(self) -> None:
        i = self.grid.currentRow()
        if i < 0 or self.editing is not None:
            return
        self.editing = i
        e = self.book.entries[i]
        self.subject.setCurrentIndex(
            self.subject.count() - 1 if e.subject is None else self.subject.findData(e.subject)
        )
        if self.kind.findText(e.kind) < 0:
            self.kind.addItem(e.kind)
        self.kind.setCurrentText(e.kind)
        self.score.setText("" if e.score is None else str(e.score))
        self.label.setText(e.label)
        self.state.setCurrentIndex(STATES.index(e.status))
        self.day.setText(e.day.isoformat() if e.day else "")
        self.add.setText(self.ctx.t("grades.update"))
        self.cancel.show()
        self.selection()

    def delete(self) -> None:
        i = self.grid.currentRow()
        t = self.ctx.t
        if (
            i >= 0
            and self.editing is None
            and QMessageBox.question(self, t("grades.title"), t("grades.confirm"))
            == QMessageBox.StandardButton.Yes
        ):
            rows = self.book.entries.copy()
            rows.pop(i)
            self.save(Book(self.book.rules, rows))

    def submit(self) -> None:
        try:
            stamp = self.day.text().strip()
            day = None
            if stamp:
                day = (
                    datetime.strptime(stamp, "%d/%m/%Y").date()
                    if "/" in stamp
                    else date.fromisoformat(stamp)
                )
            code = self.subject.currentData()
            value = parse_score(self.score.text()) if self.score.isEnabled() else None
            e = Entry(
                self.label.text().strip() or code or "",
                self.kind.currentText(),
                value,
                day,
                code,
                self.state.currentData(),
            )
            entries = self.book.entries.copy()
            if self.editing is None:
                entries.append(e)
            else:
                entries[self.editing] = e
            if self.save(Book(self.book.rules, entries)):
                self.reset()
        except (GradeError, ValueError) as exc:
            self.error(exc)

    def error(self, exc: Exception) -> None:
        if isinstance(exc, GradeError):
            self.note.setText(self.ctx.t(exc.message_key, **exc.params))
        else:
            self.note.setText(
                self.ctx.t("grades.io" if isinstance(exc, OSError) else "grades.invalid")
            )

    def save(self, book: Book) -> bool:
        try:
            self.store.save(book)
        except (OSError, GradeError) as exc:
            self.error(exc)
            return False
        self.book = book
        self.refresh()
        self.note.setText(self.ctx.t("grades.saved"))
        return True

    def load_rules(self) -> None:
        rules = self.book.rules
        self.name.setText(rules.name)
        self.editor.setPlainText(rules.to_json())
        self.source.setText(self.ctx.t("grades.source", source=rules.source))
        for box in (self.subject, self.sim_subject, self.chart_subject):
            box.blockSignals(True)
            box.clear()
            for u in rules.units:
                for m in u.subjects:
                    box.addItem(f"{m.code} · {m.name}", m.code)
            if box is self.subject:
                box.addItem(self.ctx.t("grades.auto"))
            box.blockSignals(False)
        for box in (self.kind, self.sim_kind):
            box.clear()
            box.addItems(list(dict(rules.weights)))
        self.subject.setToolTip(self.subject.currentText())
        self.reset()

    def fmt(self, value: float | None) -> str:
        if value is None:
            return "—"
        text = f"{value:.2f}"
        return (
            text.replace(".", ",")
            if self.ctx.services.config.settings.general.language == "fr"
            else text
        )

    def refresh(self) -> None:
        t = self.ctx.t
        now = self.book.report()
        sim = self.book.report(True)
        self.mean.setText(t("grades.current", value=self.fmt(now.mean)))
        self.future.setText(t("grades.projected", value=self.fmt(sim.mean)))
        a, b = self.book.absences
        self.attendance.setText(t("grades.attendance", a=a, b=b))
        details = t("grades.info", credits=f"{now.credits:g}", unknown=now.assignments.count(None))
        self.info.setText(
            (t("grades.missing" if now.provisional else "grades.complete") + " · " + details)
            if self.book.entries
            else t("grades.empty")
        )
        fill(self.grid, entry_rows(self.ctx, self.book))
        rows: list[list[str]] = []
        for unit in self.book.rules.units:
            actual = now.units[unit.code]
            rows.append(
                [
                    unit.code,
                    unit.name,
                    f"{unit.ects:g} ECTS",
                    self.fmt(actual.mean),
                    self.fmt(sim.units[unit.code].mean),
                    t("grades.complete" if actual.complete else "grades.missing"),
                ]
            )
            for m in unit.subjects:
                rows.append(
                    [
                        unit.code,
                        f"{m.code} · {m.name}",
                        f"{m.weight:g}",
                        self.fmt(now.subjects[m.code]),
                        self.fmt(sim.subjects[m.code]),
                        "",
                    ]
                )
        fill(self.means, rows)
        self.answer.clear()
        self.selection()
        self.draw()

    def build_simulator(self) -> None:
        t = self.ctx.t
        page = self.page("simulate")
        description = plain_label(t("grades.simulation_help"))
        description.setWordWrap(True)
        page.addWidget(description)
        self.sim_subject = combo()
        self.sim_kind = combo()
        self.scope = combo()
        for key in ("subject", "unit", "general"):
            self.scope.addItem(t("grades." + key), key)
        self.target = ScoreInput(self.ctx.theme)
        self.target.setRange(0, 20)
        self.target.setValue(14)
        self.answer = plain_label()
        self.answer.setWordWrap(True)
        self.answer.setObjectName("CardTitle")
        inputs = QGridLayout()
        for i, (key, w) in enumerate(
            zip(
                ("subject", "kind", "scope", "goal"),
                (self.sim_subject, self.sim_kind, self.scope, self.target),
                strict=True,
            )
        ):
            inputs.addWidget(plain_label(t("grades." + key)), 0, i)
            inputs.addWidget(w, 1, i)
        inputs.setColumnStretch(0, 3)
        inputs.setColumnStretch(1, 2)
        for box in (self.sim_subject, self.sim_kind, self.scope):
            box.currentIndexChanged.connect(self.answer.clear)
        self.target.valueChanged.connect(self.answer.clear)
        page.addLayout(inputs)
        self.compute = primary_button(t("grades.calculate"), self.calculate)
        page.addWidget(self.compute)
        page.addWidget(self.answer)
        page.addStretch()

    def calculate(self) -> None:
        try:
            result = required(
                self.book,
                self.sim_subject.currentData(),
                self.sim_kind.currentText(),
                self.target.value(),
                self.scope.currentData(),
            )
            self.answer.setText(
                self.ctx.t("grades.unreachable")
                if result is None
                else self.ctx.t("grades.minimum", value=self.fmt(result))
            )
        except GradeError as exc:
            self.answer.setText(self.ctx.t(exc.message_key))

    def draw(self) -> None:
        if self.tabs.currentIndex() != 3 or not self.chart_subject.currentData():
            return
        points = progress(self.book, self.chart_subject.currentData())
        self.caption.setText(self.ctx.t("grades.chart_help" if len(points) > 1 else "grades.few"))
        self.plot.setVisible(len(points) > 1)
        if len(points) > 1:
            self.plot.set_series([i for i, _ in points], [v for _, v in points])

    def build_rules(self) -> None:
        t = self.ctx.t
        page = self.page("rules")
        self.source = plain_label()
        self.source.setWordWrap(True)
        self.source.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        page.addWidget(self.source)
        guide = plain_label(t("grades.rule_help"))
        guide.setWordWrap(True)
        page.addWidget(guide)
        self.editor = QPlainTextEdit()
        page.addWidget(self.editor)
        actions = QHBoxLayout()
        for key, fn in (("load", self.load_file), ("export", self.export), ("reset", self.preset)):
            actions.addWidget(secondary_button(t("grades." + key), fn))
        actions.addWidget(primary_button(t("grades.apply"), self.apply_rules))
        page.addLayout(actions)

    def preset(self) -> None:
        self.editor.setPlainText(ipsa_s1().to_json())

    def apply_rules(self) -> None:
        try:
            rules = Rules.from_json(self.editor.toPlainText())
            if self.save(Book(rules, self.book.entries)):
                self.load_rules()
        except GradeError as exc:
            self.error(exc)

    def load_file(self) -> None:
        t = self.ctx.t
        path, _ = QFileDialog.getOpenFileName(self, t("grades.load"), "", t("grades.json"))
        if path:
            try:
                with Path(path).open("rb") as stream:
                    data = stream.read(500001)
                if len(data) > 500000:
                    raise GradeError(message_key="grades.limit")
                self.editor.setPlainText(Rules.from_json(data.decode("utf-8-sig")).to_json())
            except (OSError, ValueError, GradeError) as exc:
                self.error(exc)

    def export(self) -> None:
        t = self.ctx.t
        path, _ = QFileDialog.getSaveFileName(
            self, t("grades.export"), "rules.json", t("grades.json")
        )
        if path:
            try:
                dest = Path(path).resolve()
                if dest in (self.store.path.resolve(), self.store.backup.resolve()):
                    raise GradeError(message_key="grades.conflict")
                atomic(dest, Rules.from_json(self.editor.toPlainText()).to_json().encode())
            except (OSError, GradeError) as exc:
                self.error(exc)

    def choose(self) -> None:
        t = self.ctx.t
        path, _ = QFileDialog.getOpenFileName(self, t("grades.import"), "", t("grades.filter"))
        if path:
            self.read(Path(path))

    def read(self, path: Path) -> None:
        def work(task: TaskContext) -> Sheet:
            task.check_cancelled()
            return read_sheet(path)

        self.pick.setEnabled(False)
        self.note.setText(self.ctx.t("grades.loading"))
        self.job = self.ctx.services.tasks.submit(self.ctx.t("grades.import"), work)

    def finished(self, event: TaskFinished) -> None:
        if not self.job or event.task_id != self.job.task_id:
            return
        job, self.job = self.job, None
        self.pick.setEnabled(True)
        self.note.clear()
        if event.state != TaskState.SUCCEEDED:
            self.note.setText(self.ctx.t(event.message_key or "grades.file", **dict(event.params)))
            return
        dialog = ImportDialog(self.ctx, job.result(), self.book.rules)
        dialog.setParent(self, dialog.windowFlags())
        dialog.setStyleSheet(self.tabs.styleSheet())
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                self.save(Book(self.book.rules, self.book.entries + dialog.entries))
            except GradeError as exc:
                self.error(exc)
        dialog.deleteLater()
