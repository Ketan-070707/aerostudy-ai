"""Local reminders for the lifetime of the running window only."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from PySide6.QtCore import QObject, QTimer
from PySide6.QtWidgets import QApplication, QStyle, QSystemTrayIcon, QWidget

from aerostudy.revision.week import Agenda
from aerostudy.ui.notifications import NotificationCenter
from aerostudy.ui.screens.planning import Planning


class Reminders(QObject):
    def __init__(
        self,
        window: QWidget,
        planner: Planning,
        center: NotificationCenter,
        open_planner: Callable[[], None],
    ):
        super().__init__(window)
        self.window = window
        self.planner = planner
        self.center = center
        self.seen: set[datetime] = set()
        self.tray: QSystemTrayIcon | None = None
        if QApplication.platformName() == "windows" and QSystemTrayIcon.isSystemTrayAvailable():
            icon = window.windowIcon()
            if icon.isNull():
                icon = window.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView)
            self.tray = QSystemTrayIcon(icon, self)
            self.tray.setToolTip(planner.ctx.t("app.name"))
            self.tray.messageClicked.connect(open_planner)

            def activate(reason: QSystemTrayIcon.ActivationReason) -> None:
                if reason == QSystemTrayIcon.ActivationReason.Trigger:
                    open_planner()

            self.tray.activated.connect(activate)
            self.tray.show()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(15000)

    def stop(self) -> None:
        self.timer.stop()
        if self.tray:
            self.tray.hide()

    def poll(self) -> None:
        self.check(self.planner.agenda, datetime.now(UTC))

    def check(self, agenda: Agenda, now: datetime) -> None:
        self.seen = {start for start in self.seen if now - start < timedelta(minutes=1)}
        for item in agenda.sessions:
            if item.start > now:
                break
            if item.done or item.start in self.seen or now - item.start >= timedelta(minutes=1):
                continue
            self.seen.add(item.start)
            if self.window.property("focusMode"):
                continue
            t = self.planner.ctx.t
            self.center.notify("info", t("plan.reminder"), item.subject)
            self.show_native(t("app.name"), t("plan.reminder"))

    def show_native(self, title: str, message: str) -> None:
        if self.tray and self.tray.supportsMessages():
            self.tray.showMessage(title, message)
