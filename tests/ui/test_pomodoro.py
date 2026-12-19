from datetime import UTC, datetime

import pytest

from aerostudy.revision.week import Booking
from aerostudy.ui.pomodoro import Pomodoro
from tests.ui.conftest import Ui


def test_cycle(ui: Ui, monkeypatch: pytest.MonkeyPatch) -> None:
    now = 100.0
    monkeypatch.setattr("aerostudy.ui.pomodoro.monotonic", lambda: now)
    item = Booking("RDM", "Flexion", datetime.now(UTC).replace(second=0, microsecond=0), 30)
    timer = Pomodoro(ui.window, ui.ctx, item)
    timer.work.setValue(2)
    timer.rest.setValue(1)
    timer.play.click()
    now += 30.4
    timer.play.click()
    assert timer.display.text() == "01:30"
    now += 500
    timer.play.click()
    now += 90
    timer.tick()
    assert timer.resting and not timer.timer.isActive() and timer.display.text() == "01:00"
    timer.play.click()
    now += 60
    timer.tick()
    assert not timer.resting and timer.display.text() == "02:00"
    timer.reset_cycle()
    assert timer.work.isEnabled() and not timer.item.done


def test_focus(ui: Ui) -> None:
    ui.window.show()
    item = Booking("Maths", "", datetime.now(UTC).replace(second=0, microsecond=0), 25)
    timer = Pomodoro(ui.window, ui.ctx, item)
    timer.show()
    timer.focus_button.click()
    assert timer.isFullScreen()
    host = ui.window.toast_host
    before = len(host.toasts)
    ui.window.notifications.notify("info", "Silence")
    assert len(host.toasts) == before
    timer.focus_button.click()
    assert not timer.isFullScreen()
    timer.focus_button.click()
    timer.play.click()
    timer.reject()
    assert not timer.timer.isActive()
    ui.window.notifications.notify("info", "Retour")
    assert host.toasts[-1].item.title == "Retour"
