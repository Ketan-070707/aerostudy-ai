"""Screen registry: only screens that exist are listed, so the sidebar never shows a dead link.

Groups follow docs/SPEC.md §7.1 (Réviser, Laboratoires, Organiser). A group without any
screen is not displayed.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Final, Protocol

from PySide6.QtWidgets import QWidget

from aerostudy.ui.context import UiContext
from aerostudy.ui.screens.overview import OverviewScreen

GROUPS: Final = ("review", "labs", "organize")


class Screen(Protocol):
    def header_texts(self) -> tuple[str, str]:
        """Title and subtitle shown in the screen header."""
        ...


@dataclass(frozen=True)
class ScreenSpec:
    screen_id: str
    group: str
    label_key: str
    icon: str
    factory: Callable[[UiContext], QWidget]


SCREENS: Final[tuple[ScreenSpec, ...]] = (
    ScreenSpec("overview", "review", "screen.overview", "layout-dashboard", OverviewScreen),
)


def screens_by_group() -> list[tuple[str, list[ScreenSpec]]]:
    return [
        (group, [s for s in SCREENS if s.group == group])
        for group in GROUPS
        if any(s.group == group for s in SCREENS)
    ]
