"""Exercise the actual assistant route with synthetic documents and a memory-only wire."""

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from aerostudy.ai.budget import Budget
from aerostudy.ai.providers.online import Preview
from aerostudy.security.credentials import Credentials
from aerostudy.ui.consent import ConsentDialog, RouteDialog
from tests.ai.test_online import Wire
from tests.ui.conftest import Ui
from tests.ui.test_assistant_screen import embedder_factory as embedder_factory
from tests.ui.test_assistant_screen import ready


def test_empty_budget_and_default_deny(ui: Ui) -> None:
    preview = Preview("openai", "api.openai.com", "/v1/responses", "demo", b"{}", 10, 50)
    dialog = ConsentDialog(ui.window, ui.ctx, preview)
    assert not dialog.consent.isEnabled()
    dialog.accept()
    assert not dialog.result()
    assert "\n" in dialog.cost.text()
    Budget(ui.services.paths.data_dir).configure(500, 500)
    funded = ConsentDialog(ui.window, ui.ctx, preview)
    assert funded.consent.isEnabled()
    funded.accept()
    assert not funded.result()
    funded.consent.click()
    assert funded.send.isEnabled()
    funded.show()
    funded.close()
    assert not funded.result()


@pytest.mark.parametrize("index,approve", [(1, False), (1, True), (2, True)])
def test_one_time_send(
    ui: Ui, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, index: int, approve: bool
) -> None:
    ui.window.show()
    screen = ready(ui, qtbot)
    screen.profile_summary = lambda: "PRIVATE_PROFILE"
    budget = Budget(ui.services.paths.data_dir)
    budget.configure(500, 500)
    wire = Wire()
    if index == 1:
        wire.stream(
            {"type": "response.output_text.delta", "delta": "Moment [1]"},
            {
                "type": "response.completed",
                "response": {"usage": {"input_tokens": 10, "output_tokens": 4}},
            },
        )
    else:
        wire.stream(
            {"type": "message_start", "message": {"usage": {"input_tokens": 10}}},
            {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Moment [1]"}},
            {"type": "message_delta", "usage": {"output_tokens": 4}},
            {"type": "message_stop"},
        )
    monkeypatch.setattr("http.client.HTTPSConnection", wire.connect)
    reads: list[str] = []

    def read(self: Credentials, account: str) -> str:
        reads.append(account)
        return "synthetic-marker"

    monkeypatch.setattr(Credentials, "read", read)
    question = "Comment calculer le moment d'une force ?"
    screen.question.setText(question)
    views: list[bytes] = []
    badges: list[bool] = []
    screen.paid_active.connect(badges.append)

    def choose() -> None:
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, RouteDialog)
        QTimer.singleShot(3000, dialog.reject)
        assert not dialog.next_button.isEnabled()
        dialog.provider.setCurrentIndex(index)
        dialog.model.setText("test-model")
        dialog.next_button.click()

    def review() -> None:
        dialog = QApplication.activeModalWidget()
        if not isinstance(dialog, ConsentDialog):
            return
        poll.stop()
        QTimer.singleShot(3000, dialog.reject)
        assert not reads and not wire.host
        raw = dialog.payload.toPlainText()
        assert question in raw and "PRIVATE_PROFILE" not in raw and "synthetic-marker" not in raw
        assert dialog.payload.isReadOnly() and not dialog.send.isEnabled()
        views.append(raw.encode())
        if approve:
            dialog.consent.click()
            dialog.send.click()
        else:
            dialog.refuse.click()

    poll = QTimer()
    poll.timeout.connect(review)
    poll.start(20)
    QTimer.singleShot(0, choose)
    screen.paid_button.click()
    qtbot.waitUntil(lambda: not screen.busy, timeout=20000)
    poll.stop()
    assert len(views) == 1 and not badges[-1]
    assert ui.ctx.t("online.active") != ui.window.header.badge.text()
    if approve:
        assert badges == [True, False]
        assert wire.body == views[0]
        assert reads == ["openai" if index == 1 else "anthropic"]
        assert budget.snapshot().today.inputs == 10
        assert screen.messages[-1].body.toPlainText().startswith("Moment")
    else:
        assert not wire.host and not reads and not budget.snapshot().today.committed
        assert screen.question.text() == question
        assert not screen.messages
