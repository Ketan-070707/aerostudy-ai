"""Design tokens (docs/design/README.md) turned into Qt style sheets, fonts and icons.

The whole look of the application comes from :data:`DARK` and :data:`LIGHT`: widgets never
hard-code a colour, they use an ``objectName`` or a dynamic property that the style sheet
below knows about.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, fields
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import Final

from PySide6.QtCore import QByteArray, QObject, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

_log = logging.getLogger(__name__)

ASSETS: Final[Traversable] = files("aerostudy") / "assets"
FONT_FAMILIES: Final = ("Inter", "Inter Variable", "Segoe UI")
ANIMATION_MS: Final = 200


@dataclass(frozen=True)
class Tokens:
    name: str
    bg_app: str
    bg_sidebar: str
    bg_card: str
    bg_elevated: str
    bg_hover: str
    border: str
    text_primary: str
    text_secondary: str
    accent: str
    primary: str
    success: str
    warning: str
    danger: str
    on_primary: str = "#FFFFFF"


DARK: Final = Tokens(
    name="dark",
    bg_app="#101827",
    bg_sidebar="#111B2B",
    bg_card="#182336",
    bg_elevated="#202D41",
    bg_hover="#253246",
    border="#314158",
    text_primary="#F1F5FC",
    text_secondary="#A6B4C9",
    accent="#69A5FF",
    primary="#2F6BD0",  # #3475D8 in the mock-ups is 4.49:1 with white text, below AA
    success="#59D6A5",
    warning="#F4B96A",
    danger="#F87171",
)

LIGHT: Final = Tokens(
    name="light",
    bg_app="#F2F5F9",
    bg_sidebar="#FFFFFF",
    bg_card="#FFFFFF",
    bg_elevated="#EEF2F7",
    bg_hover="#E6ECF3",
    border="#DCE1E8",
    text_primary="#142033",
    text_secondary="#465974",
    accent="#2563C9",
    primary="#2F6BD0",
    success="#167A55",  # #18805A (design README) is 4.37:1 on bg_elevated, below AA
    warning="#A15C07",
    danger="#B91C1C",
)

THEME_SETTINGS: Final = ("system", "light", "dark")


def tokens_for(theme_setting: str, system_scheme: Qt.ColorScheme) -> Tokens:
    """``system`` follows Windows; an unknown Windows answer falls back to dark (mock-ups)."""
    if theme_setting == "light":
        return LIGHT
    if theme_setting == "dark":
        return DARK
    return LIGHT if system_scheme == Qt.ColorScheme.Light else DARK


def chevron(direction: str, t: Tokens) -> str:
    """Path of the arrow drawn in combo and spin boxes (QSS needs a file, in posix form).

    The SVG files are drawn for this project, in each theme's secondary text colour.
    """
    path = ASSETS / "ui" / f"chevron-{direction}-{t.name}.svg"
    return Path(str(path)).as_posix()


def build_qss(t: Tokens) -> str:
    """The application style sheet. Sizes follow the design grid (8 px, radii 6-10 px)."""
    return f"""
* {{
    font-size: 13px;
    color: {t.text_primary};
    outline: none;
}}
QMainWindow, #ContentArea {{ background: {t.bg_app}; }}
QToolTip {{
    background: {t.bg_elevated}; color: {t.text_primary};
    border: 1px solid {t.border}; border-radius: 6px; padding: 4px 8px;
}}

/* Sidebar */
#Sidebar {{ background: {t.bg_sidebar}; border-right: 1px solid {t.border}; }}
#SidebarBrand {{ font-size: 15px; font-weight: 700; }}
#SidebarLogo {{
    background: {t.primary}; color: {t.on_primary}; border-radius: 7px;
    font-size: 13px; font-weight: 700;
}}
#SidebarSection {{
    color: {t.text_secondary}; font-size: 10px; font-weight: 600; letter-spacing: 1px;
}}
#NavButton {{
    background: transparent; border: none; border-left: 3px solid transparent;
    border-radius: 6px; padding: 7px 10px; text-align: left; color: {t.text_secondary};
}}
#NavButton:hover {{ background: {t.bg_hover}; color: {t.text_primary}; }}
#NavButton:checked {{
    background: {t.bg_elevated}; color: {t.text_primary}; font-weight: 600;
    border-left: 3px solid {t.accent}; border-top-left-radius: 2px;
    border-bottom-left-radius: 2px;
}}
#NavButton:focus {{ border: 1px solid {t.accent}; border-left: 3px solid {t.accent}; }}
#IconButton {{
    background: transparent; border: none; border-radius: 6px; padding: 6px;
}}
#IconButton:hover {{ background: {t.bg_hover}; }}
#IconButton:focus {{ border: 1px solid {t.accent}; }}
#ProfileCard {{
    background: {t.bg_card}; border: 1px solid {t.border}; border-radius: 10px;
}}
#Avatar {{
    background: {t.bg_elevated}; color: {t.accent}; border-radius: 15px;
    font-weight: 700;
}}
#ProfileName {{ font-weight: 600; }}
#ProfileDetail {{ color: {t.text_secondary}; font-size: 11px; }}

/* Screen header */
#ScreenTitle {{ font-size: 23px; font-weight: 700; }}
#ScreenSubtitle {{ color: {t.text_secondary}; }}
#StatusBadge {{
    background: {t.bg_elevated}; border-radius: 6px; padding: 5px 10px;
    font-size: 12px; font-weight: 600; color: {t.text_secondary};
}}
#StatusBadge[tone="success"] {{ color: {t.success}; }}
#StatusBadge[tone="warning"] {{ color: {t.warning}; }}
#StatusBadge[tone="danger"] {{ color: {t.danger}; }}

/* Cards and content */
#Card {{ background: {t.bg_card}; border: 1px solid {t.border}; border-radius: 10px; }}
#CardTitle {{ font-size: 14px; font-weight: 600; }}
#Secondary {{ color: {t.text_secondary}; }}
#Caption {{ color: {t.text_secondary}; font-size: 12px; }}
QLabel[tone="success"] {{ color: {t.success}; }}
QLabel[tone="warning"] {{ color: {t.warning}; }}
QLabel[tone="danger"] {{ color: {t.danger}; }}
QLabel[tone="secondary"] {{ color: {t.text_secondary}; }}
#KpiValue {{ font-size: 26px; font-weight: 700; }}
#EmptyTitle {{ font-size: 15px; font-weight: 600; }}
#Kbd {{
    background: {t.bg_elevated}; border: 1px solid {t.border}; border-radius: 5px;
    padding: 2px 6px; font-size: 12px; font-weight: 600;
}}
#ExampleTag {{
    background: {t.bg_elevated}; color: {t.warning}; border-radius: 6px; padding: 2px 8px;
    font-size: 11px; font-weight: 600;
}}

/* Buttons and fields */
#PrimaryButton {{
    background: {t.primary}; color: {t.on_primary}; border: none; border-radius: 7px;
    padding: 8px 16px; font-weight: 600;
}}
#PrimaryButton:hover {{ background: {t.accent}; color: {t.on_primary}; }}
#PrimaryButton:focus {{ border: 2px solid {t.text_primary}; }}
#PrimaryButton:disabled {{ background: {t.bg_elevated}; color: {t.text_secondary}; }}
#SecondaryButton {{
    background: transparent; color: {t.text_primary}; border: 1px solid {t.border};
    border-radius: 7px; padding: 7px 14px;
}}
#SecondaryButton:hover {{ background: {t.bg_hover}; }}
#DangerButton {{
    background: transparent; color: {t.danger}; border: 1px solid {t.danger};
    border-radius: 7px; padding: 7px 14px;
}}
#DangerButton:hover {{ background: {t.bg_hover}; }}
#DangerButton:focus {{ border: 2px solid {t.danger}; }}
#DangerButton:disabled {{ color: {t.text_secondary}; border: 1px dashed {t.border}; }}
#SecondaryButton:focus {{ border: 1px solid {t.accent}; }}
QLineEdit {{
    background: {t.bg_elevated}; border: 1px solid {t.border}; border-radius: 7px;
    padding: 7px 10px; selection-background-color: {t.primary};
    selection-color: {t.on_primary};
}}
QLineEdit:focus {{ border: 1px solid {t.accent}; }}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{
    color: {t.text_secondary}; background: transparent; border: 1px dashed {t.border};
}}
QComboBox, QSpinBox {{
    background: {t.bg_elevated}; border: 1px solid {t.border}; border-radius: 7px;
    padding: 6px 10px; min-height: 20px; color: {t.text_primary};
}}
QComboBox:focus, QSpinBox:focus {{ border: 1px solid {t.accent}; }}
QComboBox {{ padding-right: 28px; }}
QComboBox::drop-down {{
    subcontrol-origin: padding; subcontrol-position: center right; width: 24px; border: none;
}}
QComboBox::down-arrow {{ image: url("{chevron("down", t)}"); width: 14px; height: 14px; }}
QSpinBox {{ padding-right: 22px; }}
QSpinBox::up-button, QSpinBox::down-button {{
    subcontrol-origin: border; width: 20px; border: none; background: transparent;
}}
QSpinBox::up-button {{ subcontrol-position: top right; margin: 3px 4px 0 0; }}
QSpinBox::down-button {{ subcontrol-position: bottom right; margin: 0 4px 3px 0; }}
QSpinBox::up-arrow {{ image: url("{chevron("up", t)}"); width: 11px; height: 11px; }}
QSpinBox::down-arrow {{ image: url("{chevron("down", t)}"); width: 11px; height: 11px; }}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
    background: {t.bg_hover}; border-radius: 4px;
}}
QComboBox QAbstractItemView {{
    background: {t.bg_card}; border: 1px solid {t.border}; padding: 4px;
    selection-background-color: {t.bg_hover}; selection-color: {t.text_primary};
    color: {t.text_primary}; outline: none;
}}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{
    width: 16px; height: 16px; border: 1px solid {t.border}; border-radius: 4px;
    background: {t.bg_elevated};
}}
QCheckBox::indicator:checked {{ background: {t.primary}; border: 1px solid {t.primary}; }}
QCheckBox::indicator:focus {{ border: 1px solid {t.accent}; }}
#SettingsNav {{ background: transparent; border: none; outline: none; }}
#SettingsNav::item {{
    padding: 9px 12px; border-radius: 7px; color: {t.text_secondary}; margin-bottom: 2px;
}}
#SettingsNav::item:hover {{ background: {t.bg_hover}; color: {t.text_primary}; }}
#SettingsNav::item:selected {{
    background: {t.bg_elevated}; color: {t.text_primary}; font-weight: 600;
}}
#BackupList {{
    background: {t.bg_elevated}; border: 1px solid {t.border}; border-radius: 7px;
    padding: 4px; outline: none;
}}
#BackupList::item {{ padding: 6px 8px; border-radius: 5px; color: {t.text_primary}; }}
#BackupList::item:selected {{ background: {t.bg_hover}; color: {t.text_primary}; }}
#SettingsScroll, #SettingsScroll > QWidget > QWidget {{ background: transparent; }}

/* Library */
#RecentDocument {{
    background: transparent; border: none; border-radius: 6px; padding: 6px 8px;
    text-align: left; color: {t.accent};
}}
#RecentDocument:hover {{ background: {t.bg_hover}; }}
#RecentDocument:focus {{ border: 1px solid {t.accent}; }}
#SecondaryButton:checked {{
    background: {t.bg_elevated}; border: 1px solid {t.accent}; color: {t.text_primary};
}}
#DocumentList, #PassageList {{
    background: {t.bg_card}; border: 1px solid {t.border}; border-radius: 10px;
    padding: 6px; outline: none;
}}
#DocumentList::item, #PassageList::item {{
    padding: 8px 10px; border-radius: 7px; color: {t.text_primary}; margin-bottom: 2px;
}}
#DocumentList::item:hover, #PassageList::item:hover {{ background: {t.bg_hover}; }}
#DocumentList::item:selected, #PassageList::item:selected {{
    background: {t.bg_elevated}; color: {t.text_primary};
}}
#PassageList::item {{ margin-bottom: 6px; border-bottom: 1px solid {t.border}; }}
#PreviewText, #ModelAnswer {{
    background: {t.bg_elevated}; border: 1px solid {t.border}; border-radius: 7px;
    padding: 6px; color: {t.text_primary}; selection-background-color: {t.primary};
    selection-color: {t.on_primary};
}}
#UserMessage {{
    background: {t.bg_elevated}; border: 1px solid {t.border}; border-radius: 10px;
}}
#AssistantMessage {{
    background: transparent; border: 1px solid {t.border}; border-left: 3px solid {t.accent};
    border-radius: 10px;
}}
#MessageAuthor {{ color: {t.text_secondary}; font-size: 12px; font-weight: 600; }}
#AnswerText {{ background: transparent; border: none; color: {t.text_primary}; }}
#ConversationThread {{ background: transparent; }}
#SourceChip {{
    color: {t.success}; border: 1px solid {t.success}; border-radius: 9px;
    padding: 3px 10px; background: transparent; font-size: 12px;
}}
#SourceChip:hover {{ background: {t.bg_hover}; }}
#SourceChip:disabled {{ color: {t.text_secondary}; border-color: {t.border}; }}
#ProposalBanner {{
    background: {t.bg_elevated}; border-left: 3px solid {t.warning}; border-radius: 5px;
    padding: 8px 10px; color: {t.text_primary};
}}
QDateEdit {{
    background: {t.bg_elevated}; border: 1px solid {t.border}; border-radius: 7px;
    padding: 6px 10px; min-height: 20px; color: {t.text_primary};
}}
QDateEdit:disabled {{
    color: {t.text_secondary}; background: transparent; border: 1px dashed {t.border};
}}
QDateEdit::drop-down {{
    subcontrol-origin: padding; subcontrol-position: center right; width: 24px; border: none;
}}
QDateEdit::down-arrow {{ image: url("{chevron("down", t)}"); width: 14px; height: 14px; }}
QSplitter::handle {{ background: transparent; width: 12px; }}
QProgressBar {{
    background: {t.border}; border: none; border-radius: 3px; max-height: 6px;
    min-height: 6px;
}}
QProgressBar::chunk {{ background: {t.accent}; border-radius: 3px; }}
QProgressBar[tone="success"]::chunk {{ background: {t.success}; }}
QProgressBar[tone="warning"]::chunk {{ background: {t.warning}; }}
QProgressBar[tone="danger"]::chunk {{ background: {t.danger}; }}

/* Menus, dialogs, palette */
QMenu {{
    background: {t.bg_card}; border: 1px solid {t.border}; border-radius: 8px; padding: 4px;
}}
QMenu::item {{ padding: 6px 24px 6px 12px; border-radius: 5px; }}
QMenu::item:selected {{ background: {t.bg_hover}; }}
QMenu::item:disabled {{ color: {t.text_secondary}; }}
QMenu::separator {{ height: 1px; background: {t.border}; margin: 4px 8px; }}
QDialog {{ background: {t.bg_card}; }}
#Palette, #NotificationPanel {{
    background: {t.bg_card}; border: 1px solid {t.border}; border-radius: 10px;
}}
#PaletteInput {{ font-size: 15px; padding: 10px 12px; }}
#PaletteList {{ background: transparent; border: none; }}
#PaletteList::item {{ padding: 8px 10px; border-radius: 6px; color: {t.text_primary}; }}
#PaletteList::item:selected {{ background: {t.bg_elevated}; color: {t.text_primary}; }}

/* Notifications */
#Toast {{
    background: {t.bg_card}; border: 1px solid {t.border}; border-radius: 10px;
}}
#NotificationTitle {{ font-weight: 600; }}

/* Work tabs */
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{
    background: transparent; color: {t.text_secondary}; padding: 7px 14px;
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{ color: {t.text_primary}; border-bottom: 2px solid {t.accent}; }}
QTabBar::tab:hover {{ color: {t.text_primary}; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t.border}; border-radius: 3px; min-height: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
"""


def load_fonts() -> str:
    """Register the embedded Inter font; returns the family actually used."""
    font_file = ASSETS / "fonts" / "InterVariable.ttf"
    font_id = QFontDatabase.addApplicationFontFromData(QByteArray(font_file.read_bytes()))
    families = QFontDatabase.applicationFontFamilies(font_id) if font_id >= 0 else []
    if not families:
        _log.warning("Embedded Inter font could not be loaded; falling back to Segoe UI")
        return "Segoe UI"
    return families[0]


def icon_svg(name: str) -> str:
    return (ASSETS / "icons" / f"{name}.svg").read_text(encoding="utf-8")


def make_icon(name: str, color: str, size: int = 18) -> QIcon:
    """A Lucide icon drawn in ``color`` (the SVGs use ``currentColor``)."""
    svg = icon_svg(name).replace("currentColor", color)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    icon = QIcon()
    for scale in (1, 2):
        pixmap = QPixmap(QSize(size * scale, size * scale))
        pixmap.fill(QColor(0, 0, 0, 0))
        painter = QPainter(pixmap)
        renderer.render(painter, QRectF(0, 0, size * scale, size * scale))
        painter.end()
        pixmap.setDevicePixelRatio(scale)
        icon.addPixmap(pixmap)
    return icon


class ThemeManager(QObject):
    """Applies a theme setting (``system``, ``light``, ``dark``) to the whole application,
    without restart, and follows Windows while the setting is ``system``."""

    changed = Signal(object)  # Tokens

    def __init__(self, app: QApplication, theme_setting: str = "system") -> None:
        super().__init__(app)
        self._app = app
        self._setting = theme_setting if theme_setting in THEME_SETTINGS else "system"
        self.reduce_animations = False
        self.family = load_fonts()
        font = QFont()
        font.setFamilies([self.family, *FONT_FAMILIES])
        font.setPixelSize(13)
        app.setFont(font)
        self.tokens = DARK
        QGuiApplication.styleHints().colorSchemeChanged.connect(self._on_system_change)
        self.apply(self._setting)

    @property
    def setting(self) -> str:
        return self._setting

    @property
    def animation_ms(self) -> int:
        return 0 if self.reduce_animations else ANIMATION_MS

    def apply(self, theme_setting: str) -> None:
        if theme_setting not in THEME_SETTINGS:
            raise ValueError(f"unknown theme {theme_setting!r}")
        self._setting = theme_setting
        scheme = QGuiApplication.styleHints().colorScheme()
        self.tokens = tokens_for(theme_setting, scheme)
        self._app.setStyleSheet(build_qss(self.tokens))
        _log.info("Theme %s applied (setting %s)", self.tokens.name, theme_setting)
        self.changed.emit(self.tokens)

    def _on_system_change(self, _scheme: Qt.ColorScheme) -> None:
        if self._setting == "system":
            self.apply("system")


def token_names() -> list[str]:
    return [f.name for f in fields(Tokens)]
