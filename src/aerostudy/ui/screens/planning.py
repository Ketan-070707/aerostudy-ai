"""Local weekly planner and transactional editing of study sessions."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, time, timedelta, tzinfo
from pathlib import Path

from PySide6.QtCore import (
    QDate,
    QIODevice,
    QLocale,
    QPoint,
    QRect,
    QSaveFile,
    Qt,
    QTime,
    QTimer,
    QTimeZone,
)
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QDateEdit,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QMessageBox,
    QScrollArea,
    QSpinBox,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.revision.ics import busy_intervals
from aerostudy.revision.slots import Interval
from aerostudy.revision.week import Agenda, Booking
from aerostudy.ui.calendar_zone import CalendarZone, CalendarZones
from aerostudy.ui.components import plain_label, primary_button, secondary_button, text_field
from aerostudy.ui.context import UiContext
from aerostudy.ui.pomodoro import Pomodoro

GUTTER = 60
HOUR = 84


def local_start(day: date, minute: int, zone: tzinfo) -> datetime:
    stamp = datetime.combine(day, time.min, zone) + timedelta(minutes=minute)
    if stamp.utcoffset() != stamp.replace(fold=1).utcoffset():
        raise ValueError("Ambiguous wall time")
    return stamp


class BookingEditor(QDialog):
    def __init__(self, owner: Planning, start: datetime, item: Booking | None):
        super().__init__(owner)
        t = owner.ctx.t
        self.setWindowTitle(t("plan.edit" if item else "plan.session"))
        self.setMinimumWidth(390)
        form = QFormLayout(self)
        self.subject = text_field(t("plan.subject"))
        self.chapter = text_field(t("plan.chapter"))
        self.subject.setMaxLength(120)
        self.chapter.setMaxLength(120)
        self.day = QDateEdit(QDate(start.year, start.month, start.day))
        self.day.setCalendarPopup(True)
        self.day.setDisplayFormat("dd/MM/yyyy")
        self.clock = QTimeEdit(QTime(start.hour, start.minute))
        self.clock.setDisplayFormat("HH:mm")
        self.minutes = QSpinBox()
        self.minutes.setRange(25, 50)
        self.minutes.setValue(item.minutes if item else 50)
        self.completed_box = QCheckBox(t("plan.done"))
        if item:
            self.subject.setText(item.subject)
            self.chapter.setText(item.chapter)
            self.completed_box.setChecked(item.done)
        form.addRow(t("plan.subject"), self.subject)
        form.addRow(t("plan.chapter"), self.chapter)
        form.addRow(t("grades.day"), self.day)
        form.addRow(t("plan.start"), self.clock)
        form.addRow(t("plan.minutes"), self.minutes)
        form.addRow(self.completed_box)
        self.note = plain_label()
        self.note.setWordWrap(True)
        form.addRow(self.note)
        self.pomodoro = secondary_button(
            t("plan.launch"), lambda: self.apply(owner, item, launch=True)
        )
        form.addRow(self.pomodoro)
        actions = QHBoxLayout()
        self.save = primary_button(t("plan.save"), lambda: self.apply(owner, item))
        actions.addWidget(secondary_button(t("plan.cancel"), self.reject))
        if item:
            actions.addWidget(secondary_button(t("plan.remove"), lambda: self.delete(owner, item)))
        actions.addWidget(self.save)
        form.addRow(actions)

    def apply(self, owner: Planning, item: Booking | None, *, launch: bool = False) -> None:
        d = self.day.date()
        c = self.clock.time()
        day = date(d.year(), d.month(), d.day())
        try:
            start = local_start(day, c.hour() * 60 + c.minute(), owner.zone)
            entry = Booking(
                self.subject.text().strip(),
                self.chapter.text().strip(),
                start,
                self.minutes.value(),
                self.completed_box.isChecked(),
            )
            updated = owner.agenda.put(entry, item)
        except ValueError:
            self.note.setText(owner.ctx.t("plan.conflict"))
            return
        if owner.commit(updated):
            owner.navigate(day)
            owner.viewport_scroll.verticalScrollBar().setValue(max(0, (c.hour() - 2) * HOUR))
            self.accept()
            if launch:
                timer = Pomodoro(owner.window(), owner.ctx, entry)
                timer.exec()
                timer.deleteLater()
        else:
            self.note.setText(owner.ctx.t("plan.io"))

    def delete(self, owner: Planning, item: Booking) -> None:
        t = owner.ctx.t
        if QMessageBox.question(
            self, t("plan.remove"), t("plan.confirm")
        ) == QMessageBox.StandardButton.Yes and owner.commit(owner.agenda.remove(item)):
            self.accept()


class Timeline(QWidget):
    def __init__(self, owner: Planning):
        super().__init__()
        self.owner = owner
        self.setFixedHeight(HOUR * 24)
        self.rectangles: list[tuple[QRect, Booking]] = []
        self.press = QPoint()
        self.original: Booking | None = None
        self.resizing = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        owner = self.owner
        t = owner.ctx.theme.tokens
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(t.bg_card))
        self.rectangles.clear()
        width = (self.width() - GUTTER) / 7
        p.setPen(QColor(t.border))
        for i in range(8):
            x = GUTTER + round(i * width)
            p.drawLine(x, 0, x, self.height())
        for h in range(24):
            y = h * HOUR
            p.setPen(QColor(t.border))
            p.drawLine(GUTTER, y, self.width(), y)
            p.setPen(QColor(t.text_secondary))
            p.drawText(7, y + 16, f"{h:02d}:00")
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for block in owner.agenda.busy:
            self.draw_block(p, width, block, None, t.text_secondary)
        palette = (t.primary, t.success, t.accent, t.warning)
        for item in owner.agenda.sessions:
            color = t.success if item.done else palette[sum(map(ord, item.subject)) % len(palette)]
            self.draw_block(p, width, item.slot, item, color)
        p.end()

    def draw_block(
        self, p: QPainter, width: float, slot: Interval, item: Booking | None, color: str
    ) -> None:
        start = slot.start.astimezone(self.owner.zone)
        end = slot.end.astimezone(self.owner.zone)
        first = (start.date() - self.owner.monday).days
        last = (end.date() - self.owner.monday).days
        for day in range(max(0, first), min(7, last + 1)):
            a = start.hour * 60 + start.minute if day == first else 0
            b = end.hour * 60 + end.minute if day == last else 1440
            if b == 0 and day > first:
                continue
            r = QRect(
                GUTTER + round(day * width) + 3,
                round(a * HOUR / 60) + 2,
                int(width) - 6,
                max(4, round((b - a) * HOUR / 60) - 4),
            )
            if item:
                self.rectangles.append((r, item))
            if not self.visibleRegion().intersects(r):
                continue
            p.save()
            p.setClipRect(r)
            tint = QColor(color)
            tint.setAlpha(60 if item else 30)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(tint)
            p.drawRoundedRect(r, 6, 6)
            p.fillRect(r.left(), r.top(), 3, r.height(), QColor(color))
            p.setPen(QColor(self.owner.ctx.theme.tokens.text_primary))
            font = p.font()
            font.setBold(True)
            p.setFont(font)
            title = (
                (("✓ " if item.done else "") + item.subject)
                if item
                else self.owner.ctx.t("plan.busy")
            )

            def line(text: str, y: int, r: QRect = r) -> None:
                p.drawText(
                    r.x() + 8,
                    r.y() + y,
                    p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, r.width() - 12),
                )

            line(title, 16)
            font.setBold(False)
            p.setFont(font)
            if item and item.chapter and r.height() >= 54:
                line(item.chapter, 33)
            if r.height() >= 30:
                line(
                    f"{a // 60:02}:{a % 60:02} - {b // 60:02}:{b % 60:02}", min(r.height() - 3, 51)
                )
            p.restore()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self.press = event.position().toPoint()
        self.original = None
        for rect, item in reversed(self.rectangles):
            if rect.contains(self.press):
                self.original = item
                self.resizing = rect.bottom() - self.press.y() < 8
                break

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position().toPoint()
        day_index = int((pos.x() - GUTTER) * 7 / (self.width() - GUTTER))
        if pos.x() < GUTTER or not 0 <= day_index < 7:
            return
        day = self.owner.monday + timedelta(days=day_index)
        item = self.original
        self.original = None
        if item is None:
            self.owner.open_editor(day, min(1435, max(0, int(pos.y() * 12 / HOUR) * 5)))
            return
        delta = pos - self.press
        start = item.start.astimezone(self.owner.zone)
        if delta.manhattanLength() < 6:
            self.owner.open_editor(start.date(), start.hour * 60 + start.minute, item)
            return
        shift = round(delta.y() * 12 / HOUR) * 5
        minute = start.hour * 60 + start.minute
        if self.resizing:
            self.owner.move_booking(
                item, start.date(), minute, min(50, max(25, item.minutes + shift))
            )
        else:
            self.owner.move_booking(item, day, max(0, min(1435, minute + shift)), item.minutes)


class Planning(QWidget):
    def __init__(self, ctx: UiContext):
        super().__init__()
        self.ctx = ctx
        self.zone_name = bytes(QTimeZone.systemTimeZoneId().data()).decode() or "UTC"
        self.zone = CalendarZone(self.zone_name)
        self.agenda = Agenda()
        self.path = ctx.services.paths.data_dir / "planning.json"
        self.previous_data: bytes | None = None
        self.job: TaskHandle[tuple[Interval, ...]] | None = None
        self.monday = date.today()
        t = ctx.t
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout()
        self.previous = secondary_button(
            "←", lambda: self.navigate(self.monday - timedelta(days=7))
        )
        self.previous.setAccessibleName(t("plan.prev"))
        self.next_button = secondary_button(
            "→", lambda: self.navigate(self.monday + timedelta(days=7))
        )
        self.next_button.setAccessibleName(t("plan.next"))
        bar.addWidget(self.previous)
        bar.addWidget(secondary_button(t("plan.today"), lambda: self.navigate(date.today())))
        bar.addWidget(self.next_button)
        self.title = plain_label()
        self.title.setObjectName("CardTitle")
        bar.addWidget(self.title, 1)
        self.pick = secondary_button(t("plan.ics"), self.choose)
        bar.addWidget(self.pick)
        self.add = primary_button(t("plan.session"), self.create_booking)
        bar.addWidget(self.add)
        layout.addLayout(bar)
        self.status = plain_label()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        days = QHBoxLayout()
        days.setSpacing(0)
        days.addSpacing(GUTTER)
        self.headings = [plain_label() for _ in range(7)]
        for label in self.headings:
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setObjectName("CardTitle")
            days.addWidget(label, 1)
        layout.addLayout(days)
        self.viewport_scroll = QScrollArea()
        self.viewport_scroll.setWidgetResizable(True)
        self.timeline = Timeline(self)
        self.viewport_scroll.setWidget(self.timeline)
        days.addSpacing(self.viewport_scroll.verticalScrollBar().sizeHint().width())
        layout.addWidget(self.viewport_scroll, 1)
        self.note = plain_label()
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        ctx.theme.changed.connect(lambda: self.timeline.update())
        ctx.events.task_finished.connect(self.finished)
        try:
            if self.path.exists():
                raw = self.path.read_bytes()
                self.agenda = Agenda.decode(raw)
                self.previous_data = raw
        except (ValueError, OSError):
            self.setEnabled(False)
            self.note.setText(t("plan.io"))
        self.navigate(date.today())
        QTimer.singleShot(0, self.scroll_initial)

    def scroll_initial(self) -> None:
        self.viewport_scroll.verticalScrollBar().setValue(8 * HOUR)

    def header_texts(self) -> tuple[str, str]:
        return self.ctx.t("plan.heading"), self.ctx.t("plan.sub") + " · " + self.zone_name

    def navigate(self, day: date) -> None:
        self.monday = day - timedelta(days=day.weekday())
        sunday = self.monday + timedelta(days=6)
        t = self.ctx.t
        locale = QLocale(self.ctx.services.config.settings.general.language)
        self.title.setText(
            t(
                "plan.week",
                n=self.monday.isocalendar().week,
                start=self.monday.strftime("%d/%m"),
                end=sunday.strftime("%d/%m/%Y"),
            )
        )
        for i, label in enumerate(self.headings):
            d = self.monday + timedelta(days=i)
            label.setText(locale.toString(QDate(d.year, d.month, d.day), "ddd d"))
        items = [
            s
            for s in self.agenda.sessions
            if self.monday <= s.start.astimezone(self.zone).date() <= sunday
        ]
        self.status.setText(
            t(
                "plan.count",
                done=sum(s.done for s in items),
                n=len(items),
                minutes=sum(s.minutes for s in items),
            )
            if items
            else t("plan.empty")
        )
        self.timeline.update()
        if self.isEnabled():
            self.note.setText(t("plan.guide"))

    def commit(self, updated: Agenda) -> bool:
        try:
            if (self.path.read_bytes() if self.path.exists() else None) != self.previous_data:
                raise OSError("Stale schedule")
            data = updated.encode()
            f = QSaveFile(str(self.path))
            if (
                not f.open(QIODevice.OpenModeFlag.WriteOnly)
                or f.write(data) != len(data)
                or not f.commit()
            ):
                raise OSError("Schedule write failed")
        except OSError:
            self.note.setText(self.ctx.t("plan.io"))
            return False
        self.previous_data = data
        self.agenda = updated
        self.navigate(self.monday)
        self.note.setText(self.ctx.t("plan.saved"))
        return True

    def create_booking(self) -> None:
        today = date.today()
        self.open_editor(today if 0 <= (today - self.monday).days < 7 else self.monday, 9 * 60)

    def open_editor(self, day: date, minute: int, item: Booking | None = None) -> None:
        start = datetime.combine(day, time.min) + timedelta(minutes=minute)
        editor = BookingEditor(self, start, item)
        editor.exec()
        editor.deleteLater()

    def move_booking(self, item: Booking, day: date, minute: int, duration: int) -> None:
        try:
            new = replace(item, start=local_start(day, minute, self.zone), minutes=duration)
            self.commit(self.agenda.put(new, item))
        except ValueError:
            self.note.setText(self.ctx.t("plan.conflict"))

    def choose(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, self.ctx.t("plan.ics"), "", self.ctx.t("plan.filter")
        )
        if path:
            self.read(Path(path))

    def read(self, path: Path) -> None:
        zone = self.zone_name

        def work(task: TaskContext) -> tuple[Interval, ...]:
            task.check_cancelled()
            with path.open("rb") as stream:
                return busy_intervals(
                    stream.read(5_000_001), local=CalendarZone(zone), zones=CalendarZones()
                )

        self.pick.setEnabled(False)
        self.note.setText(self.ctx.t("plan.loading"))
        self.job = self.ctx.services.tasks.submit(self.ctx.t("plan.ics"), work)

    def finished(self, event: TaskFinished) -> None:
        if not self.job or event.task_id != self.job.task_id:
            return
        job, self.job = self.job, None
        self.pick.setEnabled(True)
        t = self.ctx.t
        if event.state != TaskState.SUCCEEDED:
            self.note.setText(t("plan.invalid"))
            return
        try:
            updated = self.agenda.import_busy(job.result())
        except ValueError:
            self.note.setText(t("plan.conflict"))
            return
        self.note.setText(t("plan.guide"))
        if (
            QMessageBox.question(
                self,
                t("plan.ics"),
                t("plan.preview", old=len(self.agenda.busy), n=len(updated.busy)),
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.commit(updated)
