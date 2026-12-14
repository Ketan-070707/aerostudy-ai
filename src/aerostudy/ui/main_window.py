"""Main window: sidebar, screen header with the AI badge, stacked screens.

Size, position, screen, maximised state, sidebar state and last screen are kept in
``window.ini`` in the data folder (never in the registry, never in the code folder).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from PySide6.QtCore import QByteArray, QSettings, Qt
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QMainWindow, QStackedWidget, QVBoxLayout, QWidget

from aerostudy.ai.status import AiStatus
from aerostudy.ui.components import ScreenHeader, ai_badge_text
from aerostudy.ui.screens import SCREENS, Screen
from aerostudy.ui.sidebar import Sidebar

if TYPE_CHECKING:
    from aerostudy.ui.context import UiContext

_log = logging.getLogger(__name__)

DEFAULT_SIZE = (1280, 800)
MINIMUM_SIZE = (1024, 640)


class MainWindow(QMainWindow):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx
        self.setWindowTitle(ctx.t("app.name"))
        self.setMinimumSize(*MINIMUM_SIZE)
        self._state = QSettings(
            str(ctx.services.paths.window_state_file), QSettings.Format.IniFormat
        )

        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.sidebar = Sidebar(ctx)
        root.addWidget(self.sidebar)

        content = QWidget()
        content.setObjectName("ContentArea")
        content.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        column = QVBoxLayout(content)
        column.setContentsMargins(32, 24, 32, 24)
        column.setSpacing(20)
        self.header = ScreenHeader()
        self.stack = QStackedWidget()
        column.addWidget(self.header)
        column.addWidget(self.stack, 1)
        root.addWidget(content, 1)
        self.setCentralWidget(central)

        self.screens: dict[str, QWidget] = {}
        for spec in SCREENS:
            widget = spec.factory(ctx)
            self.screens[spec.screen_id] = widget
            self.stack.addWidget(widget)

        self.sidebar.screen_selected.connect(self.show_screen)
        self.toggle_shortcut = QShortcut(QKeySequence("Ctrl+B"), self)
        self.toggle_shortcut.activated.connect(self.sidebar.toggle)
        ctx.ai.status_changed.connect(self.show_ai_status)
        self.show_ai_status(ctx.ai.status)

        self._restore_state()
        # Start with the focus on the content, so no button shows a focus frame before the
        # user presses Tab (keyboard navigation still reaches every control).
        content.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        content.setFocus()

    @property
    def current_screen(self) -> str:
        current = self.stack.currentWidget()
        return next(sid for sid, widget in self.screens.items() if widget is current)

    def show_screen(self, screen_id: str) -> None:
        if screen_id not in self.screens:
            _log.warning("Unknown screen %r, showing the overview", screen_id)
            screen_id = SCREENS[0].screen_id
        widget = self.screens[screen_id]
        self.stack.setCurrentWidget(widget)
        self.sidebar.select(screen_id)
        screen: Screen = widget  # type: ignore[assignment] - every registered screen has it
        self.header.set_texts(*screen.header_texts())

    def show_ai_status(self, status: AiStatus) -> None:
        url = self._ctx.services.config.settings.ai.ollama_url
        self.header.set_ai_status(*ai_badge_text(self._ctx.services.translator, status, url))

    def _restore_state(self) -> None:
        geometry = self._state.value("window/geometry")
        restored = isinstance(geometry, QByteArray) and self.restoreGeometry(geometry)
        if not restored:
            self.resize(*DEFAULT_SIZE)
        self.sidebar.set_collapsed(
            self._state.value("sidebar/collapsed", False, type=bool) is True, animate=False
        )
        last = self._state.value("window/screen", SCREENS[0].screen_id, type=str)
        self.show_screen(last if isinstance(last, str) else SCREENS[0].screen_id)

    def save_state(self) -> None:
        self._state.setValue("window/geometry", self.saveGeometry())
        self._state.setValue("sidebar/collapsed", self.sidebar.collapsed)
        self._state.setValue("window/screen", self.current_screen)
        self._state.sync()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt override
        self.save_state()
        super().closeEvent(event)
