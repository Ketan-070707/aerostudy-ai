from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from aerostudy.ai.status import AiState, AiStatus
from aerostudy.app import bootstrap
from aerostudy.app.gui import build_context
from aerostudy.core.config import ConfigStore
from aerostudy.ui import first_run
from aerostudy.ui.context import UiContext
from aerostudy.ui.first_run import FirstRunWizard
from aerostudy.ui.theme import LIGHT
from tests.ui.conftest import FakeOllama


@pytest.fixture
def ctx(qapp: QApplication, fake_ollama: FakeOllama) -> Iterator[UiContext]:
    services = bootstrap.start()
    context = build_context(qapp, services, fake_ollama)
    yield context
    context.ai.stop()
    context.events.close()
    services.shutdown()
    qapp.setStyleSheet("")


@pytest.fixture
def no_tesseract(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(first_run, "find_tesseract", _none)


def _none() -> Path | None:
    return None


def wizard(ctx: UiContext, qtbot: QtBot) -> FirstRunWizard:
    dialog = FirstRunWizard(ctx)
    qtbot.addWidget(dialog)
    return dialog


@pytest.mark.usefixtures("no_tesseract")
def test_complete_path_saves_everything(ctx: UiContext, qtbot: QtBot) -> None:
    assert not ctx.services.config.settings.general.first_run_done
    dialog = wizard(ctx, qtbot)
    assert dialog.page == "welcome"
    assert dialog.back_button.isHidden()
    dialog.theme.setCurrentIndex(dialog.theme.findData("light"))
    dialog.theme.activated.emit(dialog.theme.currentIndex())
    assert ctx.theme.tokens is LIGHT  # preview at once
    dialog.next()
    assert dialog.page == "profile"
    dialog.first_name.setText(" Ketan ")
    dialog.study_year.setText("2e année")
    dialog.study_track.setText("Aéro 2")
    dialog.next()
    assert dialog.page == "tools"
    ctx.ai.status_changed.emit(AiStatus(AiState.ACTIVE, ("qwen3:8b",)))
    assert dialog.model.isEnabled()
    dialog.model.setCurrentIndex(1)
    dialog.model.activated.emit(1)
    assert "n'est pas installé" in dialog.tesseract_state.text()
    dialog.next()
    assert dialog.page == "done"
    assert dialog.next_button.text() == "Commencer"
    dialog.next()

    settings = ConfigStore(ctx.services.paths.config_file).load()
    assert settings.general.first_run_done
    assert (settings.general.first_name, settings.general.study_track) == ("Ketan", "Aéro 2")
    assert settings.general.study_year == "2e année"
    assert settings.appearance.theme == "light"
    assert settings.ai.chat_model == "qwen3:8b"


@pytest.mark.usefixtures("no_tesseract")
def test_later_keeps_partial_answers_and_is_not_shown_again(ctx: UiContext, qtbot: QtBot) -> None:
    dialog = wizard(ctx, qtbot)
    dialog.next()
    dialog.first_name.setText("Ketan")
    dialog.later_button.click()
    settings = ctx.services.config.settings
    assert settings.general.first_run_done
    assert settings.general.first_name == "Ketan"
    assert settings.ai.chat_model == ""


@pytest.mark.usefixtures("no_tesseract")
def test_escape_also_saves(ctx: UiContext, qtbot: QtBot) -> None:
    dialog = wizard(ctx, qtbot)
    dialog.reject()
    assert ctx.services.config.settings.general.first_run_done


@pytest.mark.usefixtures("no_tesseract")
def test_language_switches_the_whole_assistant(ctx: UiContext, qtbot: QtBot) -> None:
    dialog = wizard(ctx, qtbot)
    dialog.next()
    dialog.first_name.setText("Ketan")
    dialog.back()
    dialog.language.setCurrentIndex(dialog.language.findData("en"))
    dialog.language.activated.emit(dialog.language.currentIndex())
    assert dialog.title.text() == "Welcome to AeroStudy"
    assert dialog.next_button.text() == "Next"
    dialog.next()
    assert dialog.first_name.text() == "Ketan"  # kept across the rebuild
    dialog.finish()
    assert ctx.services.config.settings.general.language == "en"
    assert ctx.t("screen.settings") == "Settings"  # the main window will be built in English


@pytest.mark.usefixtures("no_tesseract")
def test_no_model_can_be_chosen_without_ollama(ctx: UiContext, qtbot: QtBot) -> None:
    dialog = wizard(ctx, qtbot)
    ctx.ai.status_changed.emit(AiStatus(AiState.UNAVAILABLE))
    assert not dialog.model.isEnabled()
    assert "Ollama ne répond pas" in dialog.ollama_help.text()


def test_tesseract_found(
    ctx: UiContext, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    exe = tmp_path / "tesseract.exe"

    def found() -> Path | None:
        return exe

    monkeypatch.setattr(first_run, "find_tesseract", found)
    dialog = wizard(ctx, qtbot)
    assert str(exe) in dialog.tesseract_state.text()


def test_start_shows_the_assistant_once(
    qapp: QApplication, qtbot: QtBot, fake_ollama: FakeOllama, monkeypatch: pytest.MonkeyPatch
) -> None:
    from aerostudy.app.gui import start_interface

    shown: list[FirstRunWizard] = []

    def fake_exec(self: FirstRunWizard) -> int:
        shown.append(self)
        self.finish()
        return 1

    monkeypatch.setattr(FirstRunWizard, "exec", fake_exec)
    monkeypatch.setattr(first_run, "find_tesseract", _none)
    for expected in (1, 1):  # second start: not shown again
        services = bootstrap.start()
        ctx, window = start_interface(qapp, services, fake_ollama)
        qtbot.addWidget(window)
        assert len(shown) == expected
        assert window.isVisible()
        ctx.ai.stop()
        ctx.events.close()
        window.close()
        services.shutdown()
    qapp.setStyleSheet("")
