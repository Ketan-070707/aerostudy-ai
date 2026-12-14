from collections.abc import Callable

import pytest
from PySide6.QtGui import QGuiApplication
from pytestqt.qtbot import QtBot

from aerostudy.ai.status import AiState, AiStatus
from aerostudy.core.errors import BackupError
from aerostudy.core.tasks import TaskContext, TaskFinished, TaskState
from aerostudy.ui.notifications import MAX_KEPT, MAX_TOASTS, Notification, NotificationCenter
from tests.ui.conftest import Ui


def center_of(ui: Ui) -> NotificationCenter:
    return ui.window.notifications


def test_failed_task_notifies_with_translated_error(ui: Ui, qtbot: QtBot) -> None:
    def broken(_ctx: TaskContext) -> None:
        raise BackupError("disk full")

    with qtbot.waitSignal(center_of(ui).added, timeout=3000) as blocker:
        ui.services.tasks.submit("Sauvegarde manuelle", broken)
    args: list[object] = list(blocker.args or [])  # pyright: ignore[reportUnknownArgumentType, reportUnknownMemberType]
    item = args[0]
    assert isinstance(item, Notification)
    assert item.level == "error"
    assert item.title == "Échec : Sauvegarde manuelle"
    assert item.message.startswith("La sauvegarde ou la restauration a échoué")


def test_successful_and_cancelled_tasks_stay_silent(ui: Ui) -> None:
    sources = ui.window.notification_sources
    for state in (TaskState.SUCCEEDED, TaskState.CANCELLED):
        sources.on_task_finished(TaskFinished(1, "x", state))
    assert center_of(ui).items == []


def test_ai_transitions_notify_but_not_the_first_answer(ui: Ui) -> None:
    sources = ui.window.notification_sources
    sources.on_ai_status(AiStatus(AiState.ACTIVE))
    assert center_of(ui).items == []
    sources.on_ai_status(AiStatus(AiState.UNAVAILABLE))
    sources.on_ai_status(AiStatus(AiState.UNAVAILABLE))  # no repeat
    sources.on_ai_status(AiStatus(AiState.ACTIVE))
    titles = [n.title for n in center_of(ui).items]
    assert titles == ["L'IA locale est de nouveau disponible", "L'IA locale ne répond plus"]
    assert center_of(ui).items[1].message.startswith("Ollama ne répond pas à l'adresse")


def test_startup_notice_becomes_a_notification(make_ui: Callable[[], Ui]) -> None:
    first = make_ui()
    settings_file = first.services.paths.config_file
    first.window.close()
    first.ctx.ai.stop()
    first.ctx.events.close()
    first.services.shutdown()
    settings_file.write_text("{not json", encoding="utf-8")
    second = make_ui()
    items = center_of(second).items
    assert len(items) == 1 and items[0].level == "warning"
    assert "réglages" in items[0].message


def test_toasts_stack_and_close(ui: Ui, qtbot: QtBot) -> None:
    ui.window.show()
    qtbot.waitExposed(ui.window)
    center = center_of(ui)
    for i in range(MAX_TOASTS + 2):
        center.notify("info", f"Message {i}")
    host = ui.window.toast_host
    assert len(host.toasts) == MAX_TOASTS
    assert [t.item.title for t in host.toasts][-1] == f"Message {MAX_TOASTS + 1}"
    bottom = host.toasts[-1].geometry()
    assert bottom.right() <= ui.window.width() and bottom.bottom() <= ui.window.height()
    host.toasts[-1].dismiss()
    assert len(host.toasts) == MAX_TOASTS - 1


def test_toast_hides_by_itself(ui: Ui, qtbot: QtBot) -> None:
    ui.window.show()
    center_of(ui).notify("info", "Bref")
    toast = ui.window.toast_host.toasts[0]
    toast.timer.setInterval(10)
    toast.timer.start()
    qtbot.waitUntil(lambda: ui.window.toast_host.toasts == [], timeout=2000)


def test_toast_copy(ui: Ui) -> None:
    center_of(ui).notify("error", "Titre", "Détail")
    ui.window.toast_host.toasts[0].copy()
    assert QGuiApplication.clipboard().text() == "Titre\nDétail"


def test_bell_counts_unread_and_panel_lists(ui: Ui, qtbot: QtBot) -> None:
    ui.window.show()
    button = ui.window.notification_button
    assert button.text() == ""
    assert button.panel.empty.text().startswith("Aucune notification")
    center_of(ui).notify("warning", "Un")
    center_of(ui).notify("info", "Deux")
    assert button.text() == "2"
    button.open_panel()
    assert [r.item.title for r in button.panel.rows] == ["Deux", "Un"]
    assert center_of(ui).unread == 0 and button.text() == ""
    button.panel.clear_button.click()
    assert center_of(ui).items == [] and not button.panel.empty.isHidden()
    button.panel.close()


def test_history_is_bounded() -> None:
    center = NotificationCenter()
    for i in range(MAX_KEPT + 5):
        center.notify("info", str(i))
    assert len(center.items) == MAX_KEPT and center.items[0].title == str(MAX_KEPT + 4)
    with pytest.raises(ValueError):
        center.notify("loud", "x")
