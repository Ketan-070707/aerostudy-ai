"""Moodle import window and Library button, against the fake Moodle (never the real site)."""

from __future__ import annotations

import sys
from collections.abc import Iterator

import pytest
from pytestqt.qtbot import QtBot

from aerostudy.integrations.moodle import MoodleState
from aerostudy.ui.moodle_dialog import TOKEN_NAME, MoodleDialog
from aerostudy.ui.screens.library import LibraryScreen
from tests.documents.conftest import CORPUS
from tests.integrations.fake_moodle import TOKEN, FakeMoodle, serve
from tests.ui.conftest import Ui

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="the key uses Windows DPAPI")


@pytest.fixture
def moodle() -> Iterator[FakeMoodle]:
    with serve() as fake:
        fake.files = {"cm_mecanique_solide.pdf": (CORPUS / "cm_mecanique_solide.pdf").read_bytes()}
        yield fake


def connected(ui: Ui, qtbot: QtBot, moodle: FakeMoodle, token: str = TOKEN) -> MoodleDialog:
    dialog = MoodleDialog(ui.ctx)
    qtbot.addWidget(dialog)
    dialog.site.setText(moodle.base)
    dialog.token.setText(token)
    assert dialog.load_courses()
    qtbot.waitUntil(lambda: not dialog.busy, timeout=15_000)
    return dialog


def test_courses_are_listed_and_the_key_is_kept_encrypted(
    ui: Ui, qtbot: QtBot, moodle: FakeMoodle
) -> None:
    dialog = connected(ui, qtbot, moodle)
    assert dialog.courses.count() == 2
    assert dialog.status.text() == "2 cours trouvé(s). Coche ceux à importer."
    assert not dialog.import_button.isEnabled()  # nothing ticked yet
    assert dialog.secrets.has(TOKEN_NAME) and dialog.token.text() == ""
    assert dialog.token.placeholderText().startswith("Clé enregistrée")
    paths = ui.services.paths
    assert TOKEN not in paths.moodle_state_file.read_text(encoding="utf-8")
    assert TOKEN.encode() not in (paths.secrets_dir / f"{TOKEN_NAME}.bin").read_bytes()

    again = MoodleDialog(ui.ctx)  # next time: the saved key and site are used
    qtbot.addWidget(again)
    assert again.site.text() == moodle.base
    assert again.load_courses()
    qtbot.waitUntil(lambda: not again.busy, timeout=15_000)
    assert again.courses.count() == 2


def test_wrong_key_is_explained_and_not_saved(ui: Ui, qtbot: QtBot, moodle: FakeMoodle) -> None:
    dialog = connected(ui, qtbot, moodle, token="0" * 32)
    assert dialog.status.text().startswith("Moodle refuse cette clé.")
    assert not dialog.courses.isVisible() and not dialog.secrets.has(TOKEN_NAME)


def test_plain_http_site_is_refused_without_request(
    ui: Ui, qtbot: QtBot, moodle: FakeMoodle
) -> None:
    dialog = MoodleDialog(ui.ctx)
    qtbot.addWidget(dialog)
    dialog.site.setText("http://moodle.ecole.fr")
    dialog.token.setText(TOKEN)
    assert not dialog.load_courses()
    assert dialog.status.text().startswith("L'adresse de Moodle doit commencer par https://")
    assert moodle.calls == []


def test_without_key_nothing_is_asked(ui: Ui, qtbot: QtBot, moodle: FakeMoodle) -> None:
    dialog = MoodleDialog(ui.ctx)
    qtbot.addWidget(dialog)
    dialog.site.setText(moodle.base)
    assert not dialog.load_courses()
    assert dialog.status.text() == "Colle d'abord ta clé de sécurité Moodle."


def test_forget_key(ui: Ui, qtbot: QtBot, moodle: FakeMoodle) -> None:
    dialog = connected(ui, qtbot, moodle)
    assert dialog.forget_button.isVisibleTo(dialog)
    dialog.forget_key()
    assert not dialog.secrets.has(TOKEN_NAME)
    assert dialog.status.text() == "Clé effacée de cet ordinateur."


def test_ticked_course_is_imported_in_the_library(ui: Ui, qtbot: QtBot, moodle: FakeMoodle) -> None:
    from PySide6.QtCore import Qt

    dialog = connected(ui, qtbot, moodle)
    dialog.courses.item(1).setCheckState(Qt.CheckState.Checked)  # « Mécanique du solide »
    assert dialog.import_button.isEnabled()
    dialog.import_button.click()
    assert [c.id for c in dialog.chosen] == [3]
    assert MoodleState.load(ui.services.paths.moodle_state_file).courses == [3]

    ui.window.show_screen("library")
    screen = ui.window.screens["library"]
    assert isinstance(screen, LibraryScreen)
    assert screen.moodle_button.text() == "Moodle"
    screen.ask_moodle = lambda _ctx, _parent: dialog
    assert screen.open_moodle()
    qtbot.waitUntil(lambda: not screen.importing, timeout=30_000)
    names = [d.original_name for d in ui.services.library.documents()]
    assert names == ["cm_mecanique_solide.pdf"]
    assert moodle.downloads == ["cm_mecanique_solide.pdf"]
    assert not ui.services.paths.moodle_download_dir.exists()


def test_saved_key_is_never_sent_to_another_site(ui: Ui, qtbot: QtBot, moodle: FakeMoodle) -> None:
    connected(ui, qtbot, moodle)
    other = MoodleDialog(ui.ctx)
    qtbot.addWidget(other)
    other.site.setText("https://autre-moodle.example")
    assert not other.load_courses()  # the saved key belongs to the first site only
    assert other.status.text() == "Colle d'abord ta clé de sécurité Moodle."
