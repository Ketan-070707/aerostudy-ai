"""Diagnostics section: real measurements of this app on this computer (docs/SPEC.md §8.20).

Memory and processor are sampled every 2 s, only while the section is visible. Folder sizes
are measured in a background task. What cannot be measured says so; nothing is estimated.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Final

import PySide6
from PySide6.QtCore import QLocale, Qt, QTimer, qVersion
from PySide6.QtGui import QGuiApplication, QHideEvent, QShowEvent
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from sqlalchemy import func, select

from aerostudy.ai.budget import Budget, usd
from aerostudy.ai.local import is_local_url
from aerostudy.ai.providers.base import LoadedModel, ProviderError
from aerostudy.ai.status import AiState, AiStatus
from aerostudy.core.diagnostics import (
    SIZE_GROUPS,
    CpuMeter,
    data_sizes,
    disk_free,
    human_size,
    process_memory,
    versions,
)
from aerostudy.core.logs import redact, safe_url
from aerostudy.core.tasks import TaskContext, TaskFinished, TaskState
from aerostudy.database import migrate
from aerostudy.database.models import SearchChunk
from aerostudy.documents.tesseract import find_tesseract
from aerostudy.ui.components import ai_badge_text, secondary_button
from aerostudy.ui.performance import Heartbeat

if TYPE_CHECKING:
    from aerostudy.ui.context import UiContext

_log = logging.getLogger(__name__)

SAMPLE_MS: Final = 2000


class _Rows:
    """Label / value grid, also exported as plain text for the report."""

    def __init__(self, layout: QVBoxLayout, title: str) -> None:
        heading = QLabel(title)
        heading.setObjectName("CardTitle")
        layout.addWidget(heading)
        self.title = title
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(24)
        self.grid.setVerticalSpacing(6)
        self.grid.setColumnMinimumWidth(0, 220)
        self.grid.setColumnStretch(1, 1)
        layout.addLayout(self.grid)
        self.values: dict[str, tuple[QLabel, QLabel]] = {}

    def set(self, key: str, label: str, value: str) -> None:
        if key not in self.values:
            row = len(self.values)
            name = QLabel(label)
            name.setObjectName("Secondary")
            shown = QLabel()
            shown.setTextFormat(Qt.TextFormat.PlainText)
            shown.setWordWrap(True)
            self.grid.addWidget(name, row, 0)
            self.grid.addWidget(shown, row, 1)
            self.values[key] = (name, shown)
        self.values[key][1].setText(value)

    def text(self) -> str:
        lines = [self.title]
        lines += [f"  {name.text()} : {value.text()}" for name, value in self.values.values()]
        return "\n".join(lines)


class DiagnosticsPanel(QWidget):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx
        self._english = ctx.services.translator.language == "en"
        self._cpu = CpuMeter()
        self._sizes_task: int | None = None
        t = ctx.t
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.app_rows = _Rows(layout, t("diag.app"))
        layout.addSpacing(10)
        self.data_rows = _Rows(layout, t("diag.data"))
        layout.addSpacing(10)
        self.service_rows = _Rows(layout, t("diag.services"))
        layout.addSpacing(10)
        self.version_rows = _Rows(layout, t("diag.versions"))
        layout.addSpacing(10)
        self.heartbeat = Heartbeat(self)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.refresh_button = secondary_button(t("diag.refresh"), self.refresh)
        self.copy_button = secondary_button(t("diag.copy"), self.copy_report)
        buttons.addWidget(self.refresh_button)
        buttons.addWidget(self.copy_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        self.copied = QLabel(t("diag.copied"))
        self.copied.setObjectName("Caption")
        self.copied.hide()
        layout.addWidget(self.copied)

        self.timer = QTimer(self)
        self.timer.setInterval(SAMPLE_MS)
        self.timer.timeout.connect(self.sample_process)
        ctx.ai.status_changed.connect(self.show_ai)
        ctx.settings.changed.connect(self._on_settings_changed)
        ctx.events.task_finished.connect(self._on_task_finished)
        self.app_rows.set("ram", t("diag.ram"), t("diag.measuring"))
        self.app_rows.set("cpu", t("diag.cpu"), t("diag.measuring"))
        self.sample_process()
        for key in ("total", *SIZE_GROUPS, "free"):
            self.data_rows.set(key, t(f"diag.size.{key}"), t("diag.measuring"))
        self.show_noor(False)
        self.show_ai(ctx.ai.status)
        # Read versions, OCR paths and database metadata only when diagnostics are opened.

    # ----- life cycle -----
    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt override
        super().showEvent(event)
        self.timer.start()
        self.refresh()

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802 - Qt override
        self.timer.stop()
        super().hideEvent(event)

    def refresh(self) -> None:
        self.sample_process()
        self.show_static()
        self.measure_sizes()

    # ----- measurements -----
    def _size(self, size: int | None) -> str:
        return self._ctx.t("diag.unavailable") if size is None else human_size(size, self._english)

    def sample_process(self) -> None:
        t = self._ctx.t
        metrics = self.heartbeat.metrics
        self.app_rows.set(
            "stalls",
            t("diag.stalls"),
            t("diag.gaps", count=metrics.stalls, peak=round(metrics.peak_ms)),
        )
        for key, total, count in (
            ("ttft", metrics.first_sum, metrics.first_count),
            ("answer", metrics.total_sum, metrics.total_count),
        ):
            value = (
                t("diag.mean", seconds=f"{total / count:.2f}", count=count)
                if count
                else t("diag.unavailable")
            )
            self.app_rows.set(key, t("diag." + key), value)
        memory = process_memory()
        self.app_rows.set(
            "ram",
            t("diag.ram"),
            t("diag.unavailable")
            if memory is None
            else t(
                "diag.ram_value",
                used=self._size(memory.working_set_bytes),
                private=self._size(memory.private_bytes),
            ),
        )
        cpu = self._cpu.sample()
        if cpu is not None:
            locale = QLocale(QLocale.Language.English if self._english else QLocale.Language.French)
            self.app_rows.set("cpu", t("diag.cpu"), f"{locale.toString(cpu, 'f', 1)} %")

    def measure_sizes(self) -> None:
        if self._sizes_task is not None:
            return
        paths = self._ctx.services.paths

        services = self._ctx.services
        ai = self._ctx.settings.settings.ai
        query = self._ai_status.state == AiState.ACTIVE and is_local_url(ai.ollama_url)
        self.service_rows.set("loaded", self._ctx.t("diag.loaded"), self._ctx.t("diag.measuring"))
        self.service_rows.set("index", self._ctx.t("diag.index"), self._ctx.t("diag.measuring"))

        def run(
            _task: TaskContext,
        ) -> tuple[dict[str, int], int | None, int, int, list[LoadedModel] | None]:
            with services.database.db.session() as session:
                documents = (
                    session.scalar(select(func.count(SearchChunk.document_id.distinct()))) or 0
                )
            stats = services.search.stats(ai.embedding_model)
            loaded = None
            if query:
                try:
                    loaded = services.ollama.loaded()
                except ProviderError:
                    _log.warning("Cannot sample loaded models")
            return data_sizes(paths), disk_free(paths.data_dir), documents, stats.passages, loaded

        handle = self._ctx.services.tasks.submit(self._ctx.t("task.diag_sizes"), run)
        self._sizes_task = handle.task_id
        self._sizes_handle = handle

    def _on_task_finished(self, event: TaskFinished) -> None:
        if event.task_id != self._sizes_task:
            return
        self._sizes_task = None
        t = self._ctx.t
        if event.state is not TaskState.SUCCEEDED:
            for name in ("loaded", "index"):
                self.service_rows.set(name, t("diag." + name), t("diag.unavailable"))
            for key in ("total", *SIZE_GROUPS, "free"):
                self.data_rows.set(key, t(f"diag.size.{key}"), t("diag.unavailable"))
            return
        sizes, free, docs, passages, loaded = self._sizes_handle.result()
        self.service_rows.set(
            "index", t("diag.index"), t("diag.indexCount", docs=docs, passages=passages)
        )
        info = t("diag.unavailable")
        if loaded is not None:
            info = ", ".join(f"{m.name} · {self._size(m.size_bytes or None)}" for m in loaded) or t(
                "diag.unloaded"
            )
        self.service_rows.set("loaded", t("diag.loaded"), info)
        self.data_rows.set("total", t("diag.size.total"), self._size(sum(sizes.values())))
        for group in SIZE_GROUPS:
            self.data_rows.set(group, t(f"diag.size.{group}"), self._size(sizes[group]))
        self.data_rows.set("free", t("diag.size.free"), self._size(free))

    def _on_settings_changed(self, _old: object, _new: object) -> None:
        self.show_ai(self._ai_status)

    def show_noor(self, active: bool) -> None:
        t = self._ctx.t
        self.service_rows.set("noor", "Noor", t("diag.enabled" if active else "noor.off"))

    def show_ai(self, status: AiStatus) -> None:
        self._ai_status = status
        t = self._ctx.t
        ai = self._ctx.settings.settings.ai
        text, _tone, explanation = ai_badge_text(
            self._ctx.services.translator, status, safe_url(ai.ollama_url)
        )
        self.service_rows.set("ollama", t("diag.ollama"), f"{text} · {explanation}")
        self.service_rows.set("ollama_url", t("settings.ollama_url"), safe_url(ai.ollama_url))
        self.service_rows.set(
            "model", t("settings.chat_model"), ai.chat_model or t("settings.model_none")
        )

    def show_static(self) -> None:
        t = self._ctx.t
        try:
            snapshot = Budget(self._ctx.services.paths.data_dir).snapshot()
            value = t(
                "online.diag",
                day=usd(snapshot.today.committed),
                month=usd(snapshot.month.committed),
            )
        except ProviderError:
            value = t("online.budgetError")
        self.service_rows.set("spending", t("online.expenses"), value)
        tesseract = find_tesseract()
        self.service_rows.set(
            "tesseract",
            t("diag.tesseract"),
            str(tesseract) if tesseract else t("diag.tesseract_missing"),
        )
        try:
            revision = migrate.current_revision(self._ctx.services.database.db.engine)
        except Exception:  # noqa: BLE001 - shown as unavailable, details in the log
            _log.warning("Database revision cannot be read", exc_info=True)
            revision = None
        self.service_rows.set(
            "database",
            t("diag.database"),
            t("diag.database_value", revision=revision) if revision else t("diag.unavailable"),
        )
        self.service_rows.set(
            "data_dir", t("settings.data_folder"), str(self._ctx.services.paths.data_dir)
        )
        rows = [*versions(), ("Qt", qVersion()), ("PySide6", PySide6.__version__)]
        for name, value in rows:
            self.version_rows.set(name, name, value)

    def report(self) -> str:
        """Text meant to be shared (e.g. in a bug report): secrets masked, and the Windows
        user folder replaced by %USERPROFILE% (it contains the user name)."""
        sections = (self.app_rows, self.data_rows, self.service_rows, self.version_rows)
        text = redact("\n\n".join(rows.text() for rows in sections))
        home = str(Path.home())
        return text.replace(home, "%USERPROFILE%") if len(home) > 3 else text

    def copy_report(self) -> None:
        """Into the clipboard only: nothing is sent anywhere."""
        clipboard = QGuiApplication.clipboard()
        clipboard.setText(self.report())
        self.copied.show()
