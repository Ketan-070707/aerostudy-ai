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
from aerostudy.ui.screens.aeronautics import AeronauticsScreen
from aerostudy.ui.screens.assistant import AssistantScreen
from aerostudy.ui.screens.electronics import ElectronicsScreen
from aerostudy.ui.screens.exercises import ExercisesScreen
from aerostudy.ui.screens.flashcards import FlashcardsScreen
from aerostudy.ui.screens.grades import GradesScreen
from aerostudy.ui.screens.library import LibraryScreen
from aerostudy.ui.screens.maths import MathsScreen
from aerostudy.ui.screens.mechanics import MechanicsScreen
from aerostudy.ui.screens.mock_exam import MockExam
from aerostudy.ui.screens.overview import OverviewScreen
from aerostudy.ui.screens.planning import Planning
from aerostudy.ui.screens.settings import SettingsScreen
from aerostudy.ui.screens.sheets import SheetsScreen

GROUPS: Final = ("review", "labs", "organize")
BOTTOM: Final = "bottom"  # shown at the bottom of the sidebar, above the profile (§7.1)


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
    ScreenSpec("library", "review", "screen.library", "library", LibraryScreen),
    ScreenSpec("assistant", "review", "screen.assistant", "message-square", AssistantScreen),
    ScreenSpec("maths", "labs", "screen.maths", "grid", MathsScreen),
    ScreenSpec("aeronautics", "labs", "screen.aeronautics", "aircraft", AeronauticsScreen),
    ScreenSpec("mechanics", "labs", "screen.mechanics", "mechanics", MechanicsScreen),
    ScreenSpec("electronics", "labs", "screen.electronics", "electronics", ElectronicsScreen),
    ScreenSpec("flashcards", "organize", "flash.title", "library", FlashcardsScreen),
    ScreenSpec("sheets", "organize", "sheets.title", "file-text", SheetsScreen),
    ScreenSpec("exercises", "organize", "exo.title", "list", ExercisesScreen),
    ScreenSpec("mock_exam", "organize", "exam.title", "file-text", MockExam),
    ScreenSpec("planning", "organize", "plan.title", "list", Planning),
    ScreenSpec("grades", "organize", "grades.title", "list", GradesScreen),
    ScreenSpec("settings", BOTTOM, "screen.settings", "settings", SettingsScreen),
)
# Ctrl+1..9 go to the navigation screens, in sidebar order; settings has its own shortcut.
NAVIGATION: Final = tuple(s for s in SCREENS if s.group != BOTTOM)


def bottom_screens() -> list[ScreenSpec]:
    return [s for s in SCREENS if s.group == BOTTOM]


def screens_by_group() -> list[tuple[str, list[ScreenSpec]]]:
    return [
        (group, [s for s in SCREENS if s.group == group])
        for group in GROUPS
        if any(s.group == group for s in SCREENS)
    ]
