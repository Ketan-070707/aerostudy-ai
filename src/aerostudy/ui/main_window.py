"""Main window: sidebar, screen header with the AI badge, stacked screens.

Size, position, screen, maximised state, sidebar state and last screen are kept in
``window.ini`` in the data folder (never in the registry, never in the code folder).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from functools import partial
from typing import TYPE_CHECKING

from PySide6.QtCore import QByteArray, QSettings, Qt
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QMainWindow, QStackedWidget, QVBoxLayout, QWidget

from aerostudy.ai.status import AiStatus
from aerostudy.core.shortcuts import ACTIONS
from aerostudy.ui.components import ScreenHeader, ai_badge_text
from aerostudy.ui.notifications import (
    NotificationButton,
    NotificationCenter,
    NotificationSources,
    ToastHost,
)
from aerostudy.ui.palette import Command, CommandPalette, ShortcutHelp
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
        ctx.ai.status_changed.connect(self.show_ai_status)

        self.notifications = NotificationCenter(self)
        self.notification_sources = NotificationSources(ctx, self.notifications)
        self.toast_host = ToastHost(ctx, self.notifications, self)
        self.notification_button = NotificationButton(ctx, self.notifications)
        self.header.add_trailing(self.notification_button)

        self.shortcuts: dict[str, QShortcut] = {}
        self.bind_shortcuts()
        self.command_palette: CommandPalette | None = None
        self.show_ai_status(ctx.ai.status)

        self._restore_state()
        # Start with the focus on the content, so no button shows a focus frame before the
        # user presses Tab (keyboard navigation still reaches every control).
        content.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        content.setFocus()
        self.notification_sources.startup_notices(ctx.services.notices)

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

    def handlers(self) -> dict[str, Callable[[], object]]:
        """Shortcut actions that work now; the others stay reserved in the registry."""
        handlers: dict[str, Callable[[], object]] = {
            "palette": self.open_palette,
            "toggle_sidebar": self.sidebar.toggle,
            "help": self.show_shortcut_help,
        }
        for number, spec in enumerate(SCREENS[:9], start=1):
            handlers[f"screen_{number}"] = partial(self.show_screen, spec.screen_id)
        return handlers

    def bind_shortcuts(self) -> None:
        """(Re)create the QShortcuts from the registry, e.g. after a user change."""
        for shortcut in self.shortcuts.values():
            shortcut.setEnabled(False)
            shortcut.deleteLater()
        self.shortcuts = {}
        registry = self._ctx.services.shortcuts
        for action_id, handler in self.handlers().items():
            sequence = registry.sequence(action_id)
            if not sequence:
                continue
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.activated.connect(handler)
            self.shortcuts[action_id] = shortcut

    def shortcut_rows(self) -> list[tuple[str, str]]:
        registry = self._ctx.services.shortcuts
        rows: list[tuple[str, str]] = []
        for action in ACTIONS:
            if action.action_id not in self.shortcuts:
                continue
            if action.action_id.startswith("screen_"):
                number = int(action.action_id.removeprefix("screen_"))
                spec = SCREENS[number - 1]
                label = self._ctx.t("shortcut.go_to", screen=self._ctx.t(spec.label_key))
            else:
                label = self._ctx.t(action.label_key)
            rows.append((label, registry.sequence(action.action_id)))
        return rows

    def commands(self) -> list[Command]:
        t = self._ctx.t
        seq = self._ctx.services.shortcuts.sequence
        commands = [
            Command(
                f"screen.{spec.screen_id}",
                t("shortcut.go_to", screen=t(spec.label_key)),
                partial(self.show_screen, spec.screen_id),
                spec.icon,
                t("palette.keywords.screen"),
                seq(f"screen_{n}") if n <= 9 else "",
            )
            for n, spec in enumerate(SCREENS, start=1)
        ]
        theme = self._ctx.theme
        commands += [
            Command(
                "theme.light",
                t("palette.theme_light"),
                partial(theme.apply, "light"),
                "sun",
                t("palette.keywords.theme"),
            ),
            Command(
                "theme.dark",
                t("palette.theme_dark"),
                partial(theme.apply, "dark"),
                "moon",
                t("palette.keywords.theme"),
            ),
            Command(
                "theme.system",
                t("palette.theme_system"),
                partial(theme.apply, "system"),
                "monitor",
                t("palette.keywords.theme"),
            ),
            Command(
                "sidebar.toggle",
                t("shortcut.toggle_sidebar"),
                self.sidebar.toggle,
                "panel-left-close",
                "",
                seq("toggle_sidebar"),
            ),
            Command(
                "notifications.open",
                t("notify.center"),
                self.notification_button.open_panel,
                "bell",
                t("palette.keywords.notify"),
            ),
            Command(
                "shortcuts.help",
                t("shortcut.help"),
                self.show_shortcut_help,
                "keyboard",
                t("palette.keywords.shortcuts"),
                seq("help"),
            ),
        ]
        return commands

    def open_palette(self) -> CommandPalette:
        if self.command_palette is not None:
            self.command_palette.close()
            self.command_palette.deleteLater()
        self.command_palette = CommandPalette(self._ctx, self.commands(), self)
        self.command_palette.open_centered()
        return self.command_palette

    def show_shortcut_help(self) -> ShortcutHelp:
        dialog = ShortcutHelp(self._ctx, self.shortcut_rows(), self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()
        return dialog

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
