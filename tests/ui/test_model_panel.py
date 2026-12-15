"""Settings > IA locale: test, download and free models (fake provider, never Ollama)."""

import threading

import pytest
from pytestqt.qtbot import QtBot

from aerostudy.ai.providers.base import ProviderError
from aerostudy.ai.status import AiState, AiStatus
from aerostudy.ui.model_panel import ModelPanel
from tests.ai.fake_provider import FakeProvider
from tests.ui.conftest import Ui
from tests.ui.test_settings_screen import answer, screen_of


@pytest.fixture
def provider(ui: Ui) -> FakeProvider:
    fake = FakeProvider()
    ui.services.ollama = fake
    return fake


def panel_of(ui: Ui) -> ModelPanel:
    return screen_of(ui).model_panel


def choose_chat_model(ui: Ui, model: str = "qwen3.5:4b") -> None:
    assert ui.ctx.settings.update_section("ai", chat_model=model)


def test_test_without_chat_model_says_so(ui: Ui, provider: FakeProvider) -> None:
    panel = panel_of(ui)
    assert not panel.start_test()
    assert panel.status.text() == "Choisis d'abord un modèle de discussion ci-dessus."
    assert provider.calls == []


def test_model_test_streams_and_shows_measures(
    ui: Ui, qtbot: QtBot, provider: FakeProvider
) -> None:
    choose_chat_model(ui)
    panel = panel_of(ui)
    assert panel.start_test()
    assert panel.stop_button.isVisibleTo(panel) and not panel.test_button.isVisibleTo(panel)
    qtbot.waitUntil(lambda: not panel.testing, timeout=10_000)
    assert panel.answer.toPlainText() == "Réponse de test."
    text = panel.metrics.text()
    assert text.startswith("qwen3.5:4b : premier mot après 0,2 s")  # French decimals
    assert "12 jetons de question, 3 de réponse" in text
    ((model, messages),) = provider.calls
    assert model == "qwen3.5:4b"
    assert messages[0].content.startswith("En deux phrases")  # fixed question, no document
    assert panel.test_button.isVisibleTo(panel)


def test_model_test_can_be_stopped(ui: Ui, qtbot: QtBot, provider: FakeProvider) -> None:
    provider.gate = threading.Event()
    choose_chat_model(ui)
    panel = panel_of(ui)
    panel.start_test()
    panel.stop_test()
    provider.gate.set()
    qtbot.waitUntil(lambda: not panel.testing, timeout=10_000)
    assert panel.metrics.text() == "Test arrêté."


def test_model_test_error_is_explained(ui: Ui, qtbot: QtBot, provider: FakeProvider) -> None:
    provider.error = ProviderError("down", message_key="ai.error.unavailable")
    choose_chat_model(ui)
    panel = panel_of(ui)
    panel.start_test()
    qtbot.waitUntil(lambda: not panel.testing, timeout=10_000)
    assert panel.metrics.text() == "Ollama ne répond pas. Vérifie qu'il est lancé."


def test_download_needs_confirmation(ui: Ui, qtbot: QtBot, provider: FakeProvider) -> None:
    panel = panel_of(ui)
    texts: list[str] = []

    def refuse(_title: str, text: str) -> bool:
        texts.append(text)
        return False

    panel.ask_model = lambda: "granite-embedding:278m"
    panel.confirm = refuse
    assert not panel.start_download()
    assert provider.pulled == []
    (text,) = texts
    assert "Taille : " in text and "Licence : Apache-2.0" in text
    assert "Espace libre sur le disque : " in text


def test_download_with_progress(ui: Ui, qtbot: QtBot, provider: FakeProvider) -> None:
    panel = panel_of(ui)
    panel.ask_model = lambda: "  granite-embedding:278m "
    panel.confirm = answer(True)
    assert panel.start_download()
    assert panel.download_box.isVisibleTo(panel) and not panel.download_button.isEnabled()
    qtbot.waitUntil(lambda: not panel.downloading, timeout=10_000)
    assert provider.pulled == ["granite-embedding:278m"]
    assert panel.status.text().startswith("« granite-embedding:278m » est téléchargé")
    assert not panel.download_box.isVisibleTo(panel) and panel.download_button.isEnabled()


def test_unknown_size_and_licence_are_said(ui: Ui, provider: FakeProvider) -> None:
    panel = panel_of(ui)
    texts: list[str] = []

    def refuse(_title: str, text: str) -> bool:
        texts.append(text)
        return False

    panel.ask_model = lambda: "llama3.2:1b"
    panel.confirm = refuse
    panel.start_download()
    assert "Taille : connue au début du téléchargement" in texts[0]
    assert "à vérifier sur la page du modèle" in texts[0]


def test_bad_or_installed_model_is_not_downloaded(ui: Ui, provider: FakeProvider) -> None:
    panel = panel_of(ui)
    panel.confirm = answer(True)
    panel.ask_model = lambda: "../../etc/passwd"
    assert not panel.start_download()
    assert panel.status.text().startswith("Nom de modèle invalide")
    ui.ctx.ai.status = AiStatus(AiState.ACTIVE, ("bge-m3:latest",))
    panel.ask_model = lambda: "bge-m3"
    assert not panel.start_download()
    assert panel.status.text() == "« bge-m3 » est déjà installé."
    panel.ask_model = lambda: None  # dialog closed
    assert not panel.start_download()
    assert provider.pulled == []


def test_download_can_be_cancelled(ui: Ui, qtbot: QtBot, provider: FakeProvider) -> None:
    provider.gate = threading.Event()
    panel = panel_of(ui)
    panel.ask_model = lambda: "bge-m3"
    panel.confirm = answer(True)
    panel.start_download()
    panel.stop_download()
    provider.gate.set()
    qtbot.waitUntil(lambda: not panel.downloading, timeout=10_000)
    assert panel.status.text().startswith("Téléchargement de « bge-m3 » annulé")
    assert provider.pulled == []


def test_release_memory(ui: Ui, qtbot: QtBot, provider: FakeProvider) -> None:
    panel = panel_of(ui)
    assert panel.release_memory()
    qtbot.waitUntil(lambda: panel.release_button.isEnabled(), timeout=10_000)
    assert panel.status.text().startswith("Rien à libérer")
    provider.loaded_models = ["qwen3.5:4b"]
    panel.release_memory()
    qtbot.waitUntil(lambda: panel.release_button.isEnabled(), timeout=10_000)
    assert panel.status.text() == "Mémoire libérée : qwen3.5:4b."
