import re

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWidgets import QApplication

from aerostudy.ui import theme
from aerostudy.ui.theme import DARK, LIGHT, Tokens, build_qss, make_icon, tokens_for
from tests.ui.conftest import Ui


def contrast(a: str, b: str) -> float:
    def luminance(hex_color: str) -> float:
        c = QColor(hex_color)
        channels: list[float] = []
        for v in (c.redF(), c.greenF(), c.blueF()):
            channels.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
        r, g, b_ = channels
        return 0.2126 * r + 0.7152 * g + 0.0722 * b_

    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("tokens", [DARK, LIGHT], ids=["dark", "light"])
def test_text_contrast_meets_wcag_aa(tokens: Tokens) -> None:
    for background in (tokens.bg_card, tokens.bg_app, tokens.bg_sidebar):
        assert contrast(tokens.text_primary, background) >= 4.5
        assert contrast(tokens.text_secondary, background) >= 4.5
    for color in (tokens.accent, tokens.success, tokens.warning, tokens.danger):
        assert contrast(color, tokens.bg_elevated) >= 4.5, color
    assert contrast(tokens.on_primary, tokens.primary) >= 4.5


@pytest.mark.parametrize("tokens", [DARK, LIGHT], ids=["dark", "light"])
def test_style_sheet_uses_only_tokens(tokens: Tokens) -> None:
    qss = build_qss(tokens)
    palette = {v.upper() for v in vars(tokens).values() if str(v).startswith("#")}
    used = {c.upper() for c in re.findall(r"#[0-9A-Fa-f]{6}\b", qss)}
    assert used <= palette


def test_system_setting_follows_windows() -> None:
    assert tokens_for("system", Qt.ColorScheme.Light) is LIGHT
    assert tokens_for("system", Qt.ColorScheme.Dark) is DARK
    assert tokens_for("system", Qt.ColorScheme.Unknown) is DARK
    assert tokens_for("light", Qt.ColorScheme.Dark) is LIGHT
    assert tokens_for("dark", Qt.ColorScheme.Light) is DARK


def test_embedded_inter_font_is_loaded(ui: Ui) -> None:
    assert ui.ctx.theme.family.startswith("Inter")
    assert QApplication.font().families()[0] == ui.ctx.theme.family


def test_theme_changes_without_restart(ui: Ui, qapp: QApplication) -> None:
    ui.ctx.theme.apply("light")
    assert LIGHT.bg_app in qapp.styleSheet()
    ui.ctx.theme.apply("dark")
    assert DARK.bg_app in qapp.styleSheet()
    with pytest.raises(ValueError):
        ui.ctx.theme.apply("pink")


def test_system_change_is_followed_only_in_system_mode(ui: Ui) -> None:
    seen: list[Tokens] = []
    ui.ctx.theme.changed.connect(seen.append)
    ui.ctx.theme.apply("dark")
    seen.clear()
    ui.ctx.theme._on_system_change(Qt.ColorScheme.Light)  # pyright: ignore[reportPrivateUsage]
    assert seen == []
    ui.ctx.theme.apply("system")
    seen.clear()
    ui.ctx.theme._on_system_change(QGuiApplication.styleHints().colorScheme())  # pyright: ignore[reportPrivateUsage]
    assert len(seen) == 1


def test_reduce_animations_makes_changes_immediate(ui: Ui) -> None:
    ui.ctx.theme.reduce_animations = True
    assert ui.ctx.theme.animation_ms == 0
    ui.window.sidebar.toggle()
    assert ui.window.sidebar.width() == 64


@pytest.mark.parametrize("name", ["layout-dashboard", "panel-left-close", "panel-left-open"])
def test_icons_render(ui: Ui, name: str) -> None:
    icon = make_icon(name, DARK.text_secondary)
    assert not icon.isNull()
    image = icon.pixmap(18, 18).toImage()
    assert any(image.pixelColor(x, y).alpha() > 0 for x in range(18) for y in range(18))


def test_licences_are_shipped_with_assets() -> None:
    assert (theme.ASSETS / "fonts" / "LICENSE-Inter-OFL.txt").is_file()
    assert (theme.ASSETS / "icons" / "LICENSE-Lucide-ISC.txt").is_file()
