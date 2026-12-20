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
from aerostudy.rag.index import SearchHit
from aerostudy.ui.components import ScreenHeader, ai_badge_text
from aerostudy.ui.notifications import (
    NotificationButton,
    NotificationCenter,
    NotificationSources,
    ToastHost,
)
from aerostudy.ui.palette import Command, CommandPalette, ShortcutHelp
from aerostudy.ui.profile import LearningProfile, LocalPreferences, local_summary
from aerostudy.ui.reminders import Reminders
from aerostudy.ui.screens import NAVIGATION, SCREENS, Screen
from aerostudy.ui.screens.assistant import AssistantScreen
from aerostudy.ui.screens.exercises import ExercisesScreen
from aerostudy.ui.screens.grades import GradesScreen
from aerostudy.ui.screens.library import LibraryScreen
from aerostudy.ui.screens.overview import OverviewScreen
from aerostudy.ui.screens.planning import Planning
from aerostudy.ui.screens.settings import SECTIONS, SettingsScreen
from aerostudy.ui.screens.sheets import SheetsScreen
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
        # Known before the screens are built: the settings screen shows the others as reserved.
        ctx.settings.bound_actions = frozenset(self.handlers())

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
        overview = self.screens["overview"]
        assert isinstance(overview, OverviewScreen)
        overview.open_flashcards.connect(partial(self.show_screen, "flashcards"))
        overview.training.requested.connect(self.targeted_practice)
        overview.open_settings.connect(self.open_settings)
        overview.open_palette.connect(self.open_palette)
        library = self.screens["library"]
        assert isinstance(library, LibraryScreen)
        overview.open_document.connect(self.open_document)
        overview.open_library.connect(partial(self.show_screen, "library"))
        library.documents_changed.connect(overview.refresh_recent)
        library.documents_changed.connect(self._refresh_current_header)
        # The greeting uses the first name: refresh the header when the settings change.
        ctx.settings.changed.connect(self._refresh_header)
        self._paid = False
        ctx.ai.status_changed.connect(self.show_ai_status)

        self.notifications = NotificationCenter(self)
        settings_screen = self.screens["settings"]
        assert isinstance(settings_screen, SettingsScreen)
        self.noor = settings_screen.noor
        self.noor.host = self
        self.noor.active_changed.connect(settings_screen.diagnostics.show_noor)
        self.notification_sources = NotificationSources(ctx, self.notifications)
        self.toast_host = ToastHost(ctx, self.notifications, self)
        self.notification_button = NotificationButton(ctx, self.notifications)
        self.header.add_trailing(self.notification_button)
        planner = self.screens["planning"]
        assert isinstance(planner, Planning)
        grades = self.screens["grades"]
        assert isinstance(grades, GradesScreen)
        overview.dashboard.planner = planner
        overview.dashboard.grades = grades
        overview.dashboard.requested.connect(self.show_screen)
        self.preferences = LocalPreferences(
            ctx.services.paths.data_dir / "learning-preferences.json"
        )
        assistant = self.screens["assistant"]
        assert isinstance(assistant, AssistantScreen)
        assistant.answer_measured.connect(settings_screen.diagnostics.heartbeat.metrics.answer)
        assistant.paid_active.connect(self.show_paid_status)
        assistant.profile_summary = lambda: local_summary(self.preferences, overview.training)
        assistant.set_preferred_mode(self.preferences.current.mode)

        def edit_profile() -> None:
            profile = LearningProfile(self, ctx, self.preferences, planner, overview.training)
            if profile.exec():
                assistant.set_preferred_mode(self.preferences.current.mode)
            profile.deleteLater()

        overview.dashboard.open_profile.connect(edit_profile)
        self.reminders = Reminders(self, planner, self.notifications, self.open_planning)

        self.shortcuts: dict[str, QShortcut] = {}
        self.bind_shortcuts()
        ctx.settings.shortcuts_changed.connect(self.bind_shortcuts)
        ctx.settings.deletion_requested.connect(self.close)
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

    def targeted_practice(self, topic: str) -> None:
        screen = self.screens["exercises"]
        assert isinstance(screen, ExercisesScreen)
        if screen.target(topic):
            self.show_screen("exercises")

    def show_screen(self, screen_id: str) -> None:
        if screen_id not in self.screens:
            _log.warning("Unknown screen %r, showing the overview", screen_id)
            screen_id = SCREENS[0].screen_id
        widget = self.screens[screen_id]
        self.stack.setCurrentWidget(widget)
        self.sidebar.select(screen_id)
        screen: Screen = widget  # type: ignore[assignment] - every registered screen has it
        self.header.set_texts(*screen.header_texts())

    def open_document(self, document_id: int) -> None:
        """Show a document in the library (from the overview, later from citations)."""
        self.show_screen("library")
        library = self.screens["library"]
        assert isinstance(library, LibraryScreen)
        library.select_document(document_id)

    def open_passage(self, hit: SearchHit) -> None:
        """Show a passage found by the search at its page, in the library."""
        self.show_screen("library")
        library = self.screens["library"]
        assert isinstance(library, LibraryScreen)
        library.open_passage(hit)

    def cancel_generation(self) -> bool:
        """Esc stops the visible reader before cancelling an assistant reply."""
        sheets = self.screens.get("sheets")
        if isinstance(sheets, SheetsScreen) and sheets.stop_reading():
            return True
        assistant = self.screens.get("assistant")
        return isinstance(assistant, AssistantScreen) and assistant.stop()

    def _refresh_current_header(self) -> None:
        self._refresh_header(None, None)

    def _refresh_header(self, _old: object, _new: object) -> None:
        screen: Screen = self.stack.currentWidget()  # type: ignore[assignment]
        self.header.set_texts(*screen.header_texts())

    def handlers(self) -> dict[str, Callable[[], object]]:
        """Shortcut actions that work now; the others stay reserved in the registry."""
        handlers: dict[str, Callable[[], object]] = {
            "palette": self.open_palette,
            "toggle_sidebar": self.sidebar.toggle,
            "help": self.show_shortcut_help,
            "settings": partial(self.show_screen, "settings"),
            "cancel_generation": self.cancel_generation,
        }
        for number, spec in enumerate(NAVIGATION[:9], start=1):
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
                spec = NAVIGATION[number - 1]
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
            for n, spec in enumerate(NAVIGATION, start=1)
        ]
        commands.append(
            Command(
                "screen.settings",
                t("shortcut.go_to", screen=t("screen.settings")),
                partial(self.show_screen, "settings"),
                "settings",
                t("palette.keywords.settings"),
                seq("settings"),
            )
        )
        commands += [
            Command(
                f"settings.{section}",
                t("palette.settings_section", section=t(f"settings.{section}")),
                partial(self.open_settings, section),
                "settings",
                t("palette.keywords.settings"),
            )
            for section in SECTIONS
        ]
        save_theme = self._save_theme
        commands += [
            Command(
                "theme.light",
                t("palette.theme_light"),
                partial(save_theme, "light"),
                "sun",
                t("palette.keywords.theme"),
            ),
            Command(
                "theme.dark",
                t("palette.theme_dark"),
                partial(save_theme, "dark"),
                "moon",
                t("palette.keywords.theme"),
            ),
            Command(
                "theme.system",
                t("palette.theme_system"),
                partial(save_theme, "system"),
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

    def _save_theme(self, theme: str) -> None:
        """Theme chosen from the palette: applied and kept, like in the settings."""
        self._ctx.settings.update_section("appearance", theme=theme)

    def open_settings(self, section: str = "general") -> SettingsScreen:
        screen = self.screens["settings"]
        assert isinstance(screen, SettingsScreen)
        screen.open_section(section)
        self.show_screen("settings")
        return screen

    def open_palette(self) -> CommandPalette:
        if self.command_palette is not None:
            self.command_palette.close()
            self.command_palette.deleteLater()
        self.command_palette = CommandPalette(
            self._ctx, self.commands(), self, open_passage=self.open_passage
        )
        self.command_palette.open_centered()
        return self.command_palette

    def show_shortcut_help(self) -> ShortcutHelp:
        dialog = ShortcutHelp(self._ctx, self.shortcut_rows(), self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()
        return dialog

    def show_paid_status(self, active: bool) -> None:
        self._paid = active
        self.show_ai_status(self._ctx.ai.status)

    def show_ai_status(self, status: AiStatus) -> None:
        if self._paid:
            label = self._ctx.t("online.active")
            self.header.set_ai_status(label, "warning", label)
            return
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

    def open_planning(self) -> None:
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()
        self.show_screen("planning")

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt override
        if not self._ctx.settings.delete_requested:  # nothing may be written any more
            sheets = self.screens["sheets"]
            if isinstance(sheets, SheetsScreen) and not sheets.preserve():
                event.ignore()
                return
            self.save_state()
        super().closeEvent(event)
        if event.isAccepted():
            self.noor.stop()
            self.reminders.stop()
