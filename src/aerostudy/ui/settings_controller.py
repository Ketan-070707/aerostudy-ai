"""Single entry point to change settings from the interface.

Saves at once (``ConfigStore`` writes atomically), applies what can change live (theme,
animations, profile, AI model) and tells the interface through :attr:`changed`. The language
is the exception: it takes effect at the next start (docs/SPEC.md §8.1).
"""

from __future__ import annotations

import logging
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QObject, Signal

from aerostudy.core.config import Settings, settings_from_dict, settings_to_dict
from aerostudy.core.errors import AeroStudyError, ConfigError

if TYPE_CHECKING:
    from aerostudy.app.bootstrap import Services
    from aerostudy.ui.ai_status import AiStatusWatcher
    from aerostudy.ui.theme import ThemeManager

_log = logging.getLogger(__name__)


class SettingsController(QObject):
    changed = Signal(object, object)  # old Settings, new Settings
    failed = Signal(str)  # translated error message
    shortcuts_changed = Signal()  # the shortcut registry was changed by the user
    deletion_requested = Signal()  # the user confirmed: close, then delete every data file

    def __init__(
        self,
        services: Services,
        theme: ThemeManager,
        ai: AiStatusWatcher,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._services = services
        self._theme = theme
        self._ai = ai
        # Shortcut actions that have a target in this version (set by the main window);
        # the others are shown as reserved and cannot be edited yet.
        self.bound_actions: frozenset[str] = frozenset()
        self.delete_requested = False

    @property
    def settings(self) -> Settings:
        return self._services.config.settings

    def update_section(self, section: str, **values: Any) -> bool:
        """Change some values of one section; returns ``False`` (and emits :attr:`failed`)
        if the file could not be written. Unknown sections or fields raise."""
        old = self.settings
        new = replace(old, **{section: replace(getattr(old, section), **values)})
        return self._save(old, new)

    def reset_section(self, section: str) -> bool:
        old = self.settings
        try:
            new = self._services.config.reset_section(section)
        except AeroStudyError as error:
            return self._fail(error)
        self._apply(old, new)
        return True

    def _save(self, old: Settings, new: Settings) -> bool:
        if new == old:
            return True
        _checked, issues = settings_from_dict(settings_to_dict(new))
        if issues:  # same rules as when the file is read: never save what would be rejected
            return self._fail(ConfigError("; ".join(issues)))
        try:
            self._services.config.update(new)
        except AeroStudyError as error:
            return self._fail(error)
        self._apply(old, new)
        return True

    def _fail(self, error: AeroStudyError) -> bool:
        _log.error("Settings not saved: %s", error)
        self.failed.emit(self._services.translator.error_message(error))
        return False

    def _apply(self, old: Settings, new: Settings) -> None:
        theme = self._theme
        theme.reduce_animations = new.appearance.reduce_animations
        if new.appearance.theme != theme.setting:
            theme.apply(new.appearance.theme)
        if new.ai != old.ai:
            self._ai.refresh()  # the URL or the model may have changed
        _log.info("Settings changed")
        self.changed.emit(old, new)

    def request_data_deletion(self) -> None:
        """Mark the data for deletion once everything is closed (see ``app.gui``)."""
        self.delete_requested = True
        _log.warning("The user asked to delete all data: it will be deleted on exit")
        self.deletion_requested.emit()

    @property
    def restart_needed(self) -> bool:
        """The language in the settings differs from the one the interface was built with."""
        return self.settings.general.language != self._services.translator.language
