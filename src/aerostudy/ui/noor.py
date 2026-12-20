"""Session-scoped Noor adapter. Only Qt's thread touches widgets."""

from __future__ import annotations

import logging
from concurrent.futures import Future
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from aerostudy.core.errors import AeroStudyError
from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.exams.exercises import TOPICS
from aerostudy.integrations.noor import Body, LocalAPI
from aerostudy.revision.sheets import Sheets, Source, compose
from aerostudy.revision.week import Booking
from aerostudy.ui.components import plain_label, secondary_button
from aerostudy.ui.context import UiContext
from aerostudy.ui.pomodoro import Pomodoro
from aerostudy.ui.screens.exercises import ExercisesScreen
from aerostudy.ui.screens.planning import Planning

if TYPE_CHECKING:
    from aerostudy.ui.main_window import MainWindow

_log = logging.getLogger(__name__)
type Answer = tuple[int, Body]


class NoorPanel(QWidget):
    requested = Signal(int, str, object, object)
    active_changed = Signal(bool)

    def __init__(self, ctx: UiContext):
        super().__init__()
        self.ctx = ctx
        self.host: MainWindow | None = None
        self.api: LocalAPI | None = None
        self.generation = 0
        self.jobs: dict[int, TaskHandle[int]] = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        note = plain_label(ctx.t("noor.notice"))
        note.setWordWrap(True)
        layout.addWidget(note)
        self.button = secondary_button(ctx.t("noor.enable"), self.toggle)
        layout.addWidget(self.button)
        self.status = plain_label(ctx.t("noor.off"))
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.stop)
        self.requested.connect(self.handle, Qt.ConnectionType.QueuedConnection)
        ctx.events.task_finished.connect(self.finished)

    def toggle(self) -> None:
        if self.api:
            self.stop()
            return
        generation = self.generation
        services = self.ctx.services

        def dispatch(route: str, data: Body) -> Answer:
            if route == "/search":
                query = data.get("query")
                if set(data) != {"query"} or not isinstance(query, str) or not valid(query, 200):
                    return 400, {}
                results = services.search.search(query, limit=5)
                return 200, {
                    "hits": [
                        {
                            "document_id": h.document_id,
                            "title": h.title,
                            "ref": h.unit_ref,
                            "snippet": h.snippet,
                        }
                        for h in results.hits
                    ]
                }
            future: Future[Answer] = Future()
            self.requested.emit(generation, route, data, future)
            try:
                return future.result(timeout=3)
            except TimeoutError:
                future.cancel()
                return 503, {}

        try:
            self.api = LocalAPI(services.paths.data_dir, dispatch)
        except (OSError, RuntimeError):
            _log.warning("Cannot start Noor listener")
            self.status.setText(self.ctx.t("noor.error"))
            return
        self.active_changed.emit(True)
        self.button.setText(self.ctx.t("noor.disable"))
        self.status.setText(self.ctx.t("noor.on", port=self.api.port))

    def stop(self) -> None:
        if self.api is None:
            return
        self.generation += 1
        if self.api:
            self.api.close()
            self.api = None
        for job in self.jobs.values():
            job.cancel()
        self.jobs.clear()
        self.active_changed.emit(False)
        self.button.setText(self.ctx.t("noor.enable"))
        self.status.setText(self.ctx.t("noor.off"))

    def handle(self, generation: int, route: str, data: Body, future: Future[Answer]) -> None:
        if not future.set_running_or_notify_cancel():
            return
        if self.api is None or generation != self.generation or self.ctx.settings.delete_requested:
            future.set_result((403, {}))
            return
        try:
            future.set_result(self.action(route, data))
        except (AeroStudyError, ValueError, RuntimeError):
            _log.warning("Noor action failed")
            future.set_result((503, {}))

    def action(self, route: str, data: Body) -> Answer:
        host = self.host
        if host is None:
            return 503, {}
        planner = host.screens["planning"]
        assert isinstance(planner, Planning)
        t = self.ctx.t
        if route in ("/reviews", "/progress"):
            if data:
                return 400, {}
            sessions = planner.agenda.sessions
            done = [s for s in sessions if s.done]
            if route == "/progress":
                return 200, {
                    "planned": len(sessions),
                    "completed": len(done),
                    "minutes": sum(s.minutes for s in done),
                }
            now = datetime.now(UTC)
            return 200, {
                "sessions": [
                    {
                        "start": s.start.isoformat(),
                        "minutes": s.minutes,
                        "subject": s.subject,
                        "chapter": s.chapter,
                    }
                    for s in sorted(sessions, key=lambda item: item.start)
                    if not s.done and s.start >= now
                ][:10]
            }
        if route == "/jobs":
            key = data.get("id")
            if set(data) != {"id"} or type(key) is not int:
                return 400, {}
            job = self.jobs.get(key)
            if job is None:
                return 404, {}
            result: Body = {"state": job.state.value}
            if result["state"] == "succeeded":
                result["sheet_id"] = job.result()
            return 200, result
        if route == "/sheets":
            doc = data.get("document_id")
            if set(data) != {"document_id"} or type(doc) is not int or not 1 <= doc < 2**63:
                return 400, {}
            if any(not j.wait(0) for j in self.jobs.values()):
                return 409, {}
            services = self.ctx.services
            label = t("sheets.source")

            def create(task: TaskContext) -> int:
                title = next((d.title for d in services.library.documents() if d.id == doc), None)
                if title is None:
                    raise AeroStudyError(message_key="noor.missing")
                sources = [
                    Source(
                        f"{title} · {u.kind} {u.ref}",
                        u.chapter or "",
                        u.text,
                        page=u.ref if u.kind == "page" else None,
                    )
                    for u in services.library.units(doc)
                ]
                text = compose("short", sources, title, label, task.check_cancelled)
                if not text or len(text) > 100000:
                    raise AeroStudyError(message_key="noor.missing")
                task.check_cancelled()
                return Sheets(services.database.db).save(None, title, text)

            job = services.tasks.submit(t("noor.sheet"), create)
            if len(self.jobs) >= 32:
                self.jobs.pop(next(iter(self.jobs)))
            self.jobs[job.task_id] = job
            host.notifications.notify("info", t("noor.sheet"))
            return 202, {"id": job.task_id}
        if route not in ("/focus", "/exercise"):
            return 404, {}
        if QApplication.activeModalWidget() is not None:
            return 409, {}
        if route == "/focus":
            subject = data.get("subject")
            if set(data) != {"subject"} or not isinstance(subject, str) or not valid(subject, 120):
                return 400, {}
            timer = Pomodoro(host, self.ctx, Booking(subject, "", datetime.now(UTC), 25))
            timer.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            timer.open()
            timer.toggle()
            host.notifications.notify("info", t("noor.focus"))
        else:
            topic = data.get("topic")
            if set(data) != {"topic"} or not isinstance(topic, str) or topic not in TOPICS:
                return 400, {}
            screen = host.screens["exercises"]
            assert isinstance(screen, ExercisesScreen)
            if screen.task or (
                screen.active
                and screen.response.text().strip()
                and screen.response.text().strip() != screen.last_submitted
            ):
                return 409, {}
            host.targeted_practice(topic)
            host.notifications.notify("info", t("noor.exercise"))
        if host.isMinimized():
            host.showNormal()
        host.raise_()
        host.activateWindow()
        return 200, {"ok": True}

    def finished(self, event: TaskFinished) -> None:
        if self.host and event.task_id in self.jobs and event.state == TaskState.SUCCEEDED:
            self.host.notifications.notify("success", self.ctx.t("noor.saved"))


def valid(value: str, limit: int) -> bool:
    return bool(value.strip()) and len(value) <= limit and value.isprintable()
