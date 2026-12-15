"""What every screen and component of the interface receives."""

from __future__ import annotations

from dataclasses import dataclass

from aerostudy.app.bootstrap import Services
from aerostudy.ui.ai_status import AiStatusWatcher
from aerostudy.ui.bridge import EventBridge
from aerostudy.ui.search_controller import SearchController
from aerostudy.ui.settings_controller import SettingsController
from aerostudy.ui.theme import ThemeManager


@dataclass(frozen=True)
class UiContext:
    services: Services
    theme: ThemeManager
    ai: AiStatusWatcher
    events: EventBridge
    settings: SettingsController
    search: SearchController

    def t(self, key: str, **params: str | int | float) -> str:
        return self.services.translator.t(key, **params)
