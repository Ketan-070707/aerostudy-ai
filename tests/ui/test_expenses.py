from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from aerostudy.ai.budget import Budget
from aerostudy.ai.providers.base import Usage
from aerostudy.ui.expenses import Expenses
from tests.ui.conftest import Ui
from tests.ui.test_settings_screen import screen_of


def test_limits_from_settings(ui: Ui) -> None:
    screen = screen_of(ui)
    screen.open_section("ai")
    budget = Budget(ui.services.paths.data_dir)

    def enter() -> None:
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, Expenses)
        QTimer.singleShot(2000, dialog.reject)
        assert [f.value() for f in dialog.fields] == [0, 0]
        dialog.fields[0].setValue(1.05)
        dialog.fields[1].setValue(10.03)
        dialog.save.click()
        assert dialog.note.text() == ui.ctx.t("online.limitsSaved")
        dialog.reject()

    QTimer.singleShot(0, enter)
    screen.expenses.click()
    assert (budget.snapshot().daily, budget.snapshot().monthly) == (105, 1003)
    ticket = budget.reserve("openai", "gpt-6.2-sol", 2500, 500)
    budget.settle(ticket, Usage(2500, 500, exact=True))
    again = Expenses(screen, ui.ctx)
    assert again.fields[0].value() == 1.05
    assert "$0.01" in again.labels[0].text() and "$1.04" in again.labels[0].text()
    screen.open_section("diagnostics")
    screen.diagnostics.show_static()
    assert "$0.01" in screen.diagnostics.report()


def test_broken_budget_disables_save(ui: Ui) -> None:
    budget = Budget(ui.services.paths.data_dir)
    budget.path.write_bytes(b"broken")
    dialog = Expenses(ui.window, ui.ctx)
    assert not dialog.save.isEnabled()
    assert dialog.note.text() == ui.ctx.t("online.budgetError")
    assert budget.path.read_bytes() == b"broken"


def test_second_dialog_cannot_replace_newer_limits(ui: Ui) -> None:
    dialog = Expenses(ui.window, ui.ctx)
    dialog.budget.configure(100, 200)
    dialog.fields[0].setValue(100)
    dialog.save.click()
    assert not dialog.save.isEnabled()
    assert dialog.budget.snapshot().daily == 100
