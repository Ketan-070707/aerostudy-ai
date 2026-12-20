from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from aerostudy.revision.week import Agenda, Booking
from tests.ui.conftest import Ui


def test_local_reminders(ui: Ui, monkeypatch: pytest.MonkeyPatch) -> None:
    service = ui.window.reminders
    sent: list[str] = []

    def send(title: str, message: str) -> None:
        sent.append(message)

    monkeypatch.setattr(service, "show_native", send)
    now = datetime(2026, 1, 1, 12, tzinfo=UTC)
    item = Booking("RDM", "Flexion", now, 25)
    agenda = Agenda((item,))
    service.check(agenda, now - timedelta(seconds=1))
    service.check(Agenda((replace(item, done=True),)), now)
    service.check(agenda, now + timedelta(minutes=1))
    assert not sent
    service.check(agenda, now + timedelta(seconds=15))
    service.check(agenda, now + timedelta(seconds=30))
    assert sent == [ui.ctx.t("plan.reminder")]
    assert ui.window.toast_host.toasts[-1].item.message == "RDM"
    later = now + timedelta(hours=1)
    other = Agenda((replace(item, start=later),))
    ui.window.setProperty("focusMode", True)
    service.check(other, later)
    ui.window.setProperty("focusMode", False)
    service.check(other, later + timedelta(seconds=10))
    assert len(sent) == 1
    ui.window.open_planning()
    assert ui.window.current_screen == "planning"
    service.stop()
    assert not service.timer.isActive()
