from pathlib import Path

from PySide6.QtWidgets import QLabel, QWidget
from pytestqt.qtbot import QtBot

from aerostudy.ui.components import (
    EmptyState,
    KpiCard,
    ProgressBar,
    build_menu,
    primary_button,
    secondary_button,
)
from aerostudy.ui.gallery import ComponentGallery
from aerostudy.ui.tabs import TabWorkspace
from tests.ui.conftest import Ui

SRC = Path(__file__).resolve().parents[2] / "src" / "aerostudy"


def test_tabs_open_reuse_and_close(qtbot: QtBot) -> None:
    tabs = TabWorkspace()
    qtbot.addWidget(tabs)
    tabs.open_tab("doc:1", QLabel("A"), "Cours A")
    tabs.open_tab("doc:2", QLabel("B"), "Cours B")
    assert tabs.open_tab("doc:1", QLabel("A bis"), "Cours A") == 0  # already open
    assert tabs.keys() == ["doc:1", "doc:2"] and tabs.currentIndex() == 0
    with qtbot.waitSignal(tabs.emptied):
        assert tabs.close_current()
        assert tabs.close_current()
    assert not tabs.close_current()


def test_tabs_are_not_shown_in_the_app_yet(ui: Ui) -> None:
    assert ui.window.findChildren(TabWorkspace) == []
    assert "new_tab" not in ui.window.shortcuts and "close_tab" not in ui.window.shortcuts


def test_buttons_without_action_are_disabled(ui: Ui, qtbot: QtBot) -> None:
    clicks: list[int] = []
    button = primary_button("Go", lambda: clicks.append(1))
    qtbot.addWidget(button)
    button.click()
    assert clicks == [1]
    assert not primary_button("Rien").isEnabled()
    assert not secondary_button("Rien").isEnabled()


def test_components_build(ui: Ui) -> None:
    kpi = KpiCard("Libellé", "12")
    assert kpi.value_label.text() == "12" and kpi.caption_label.isHidden()
    bar = ProgressBar(30, "warning")
    assert bar.value() == 30 and bar.property("tone") == "warning"
    empty = EmptyState("inbox", "Titre", "Texte", ui.ctx.theme.tokens)
    assert empty.action_button is None
    hits: list[str] = []
    menu = build_menu([("Un", lambda: hits.append("un")), None, ("Deux", lambda: hits.append("2"))])
    actions = menu.actions()
    assert [a.isSeparator() for a in actions] == [False, True, False]
    actions[0].trigger()
    assert hits == ["un"]


def test_gallery_builds_and_is_dev_only(ui: Ui, qtbot: QtBot) -> None:
    gallery = ComponentGallery(ui.ctx)
    qtbot.addWidget(gallery)
    texts = {w.text() for w in gallery.findChildren(QLabel)}
    assert "Exemple" in texts
    users = [
        p.relative_to(SRC)
        for p in SRC.rglob("*.py")
        if "gallery" in p.read_text(encoding="utf-8") and p.name != "gallery.py"
    ]
    assert [str(p) for p in users if "import" in (SRC / p).read_text(encoding="utf-8")] in (
        [],
        ["ui\\components.py"],
        ["ui/components.py"],
    )
    assert isinstance(gallery, QWidget)
