import logging

import pytest
from pytestqt.qtbot import QtBot

from aerostudy.ai.providers.base import Usage
from aerostudy.ai.status import AiState, AiStatus
from aerostudy.ui.performance import SessionMetrics
from aerostudy.ui.screens.assistant import AssistantScreen
from tests.ai.fake_provider import FakeProvider
from tests.ui.conftest import Ui


def test_threshold(caplog: pytest.LogCaptureFixture) -> None:
    metrics = SessionMetrics()
    with caplog.at_level(logging.WARNING):
        metrics.observe_gap(100)
        assert not caplog.records
        metrics.observe_gap(108)
        metrics.observe_gap(123)
    assert metrics.stalls == 2 and metrics.peak_ms == 123
    assert "123.0 ms" in caplog.text


def test_metrics(ui: Ui, qtbot: QtBot) -> None:
    fake = FakeProvider()
    fake.loaded_models.append("test-model")
    ui.services.ollama = fake
    ui.window.show()
    panel = ui.window.open_settings("general").diagnostics
    assistant = ui.window.screens["assistant"]
    assert isinstance(assistant, AssistantScreen)
    assistant.answer_measured.emit(Usage(first_token_s=1.5, total_s=3))
    assistant.answer_measured.emit(Usage(total_s=4))
    panel.show_ai(AiStatus(AiState.ACTIVE))
    ui.window.open_settings("diagnostics")
    qtbot.waitUntil(lambda: "test-model" in panel.report(), timeout=10000)
    assert "3.50 s" in panel.report() and "1.50 s" in panel.report()
    assert "0 document" in panel.report()
    panel.show_noor(True)
    assert ui.ctx.t("diag.enabled") in panel.report()
