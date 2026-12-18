from pytestqt.qtbot import QtBot

from aerostudy.exams.papers import Item
from aerostudy.ui.screens.mock_exam import MockExam
from tests.ui.conftest import Ui


def test_attempt(ui: Ui, qtbot: QtBot) -> None:
    ui.window.show()
    ui.window.show_screen("mock_exam")
    screen = ui.window.screens["mock_exam"]
    assert isinstance(screen, MockExam)
    screen.populate(
        [
            Item("M", "moment", 4, 2, "Produit"),
            Item("B", "mc", 1, 1, "Unités", "Force ?", "N", "N|Pa"),
        ]
    )
    screen.begin.click()
    qtbot.waitUntil(lambda: screen.job is None, timeout=10000)
    assert screen.run and not screen.run.closed
    assert not screen.tabs.isTabEnabled(0)
    screen.answer.setPlainText("5 N·m")
    screen.next_button.click()
    screen.options.setCurrentIndex(0)
    saved = screen.store.latest()
    assert saved and saved.index == 1 and saved.answers == ["5 N·m", "N"]
    screen.previous.click()
    assert screen.answer.toPlainText() == "5 N·m"
    screen.run.deadline = 0
    screen.refresh_time()
    assert screen.tabs.isTabEnabled(0)
    assert screen.run.closed
    assert screen.answer.isReadOnly()
    assert not screen.submit.isEnabled()


def test_analysis(ui: Ui, qtbot: QtBot) -> None:
    from aerostudy.documents.library import Metadata
    from tests.ai.fake_provider import FakeProvider
    from tests.ui.test_library_screen import CORPUS, import_and_wait, screen_of

    ui.window.show()
    import_and_wait(
        screen_of(ui),
        qtbot,
        [CORPUS / "cm_mecanique_solide.pdf", CORPUS / "td_statique_corrige.pdf"],
    )
    for doc in ui.services.library.documents():
        kind = "exam" if doc.original_name.startswith("cm") else "solution"
        ui.services.library.update_metadata(
            doc.id, Metadata(doc.title, None, kind, None, None, False)
        )
    fake = FakeProvider(
        chunks=['[{"section":"RDM","topic":"beam","points":2,"minutes":4,"method":"Bilan"}]']
    )
    ui.services.ollama = fake
    assert ui.ctx.settings.update_section("ai", chat_model=fake.installed[0])
    ui.window.show_screen("mock_exam")
    screen = ui.window.screens["mock_exam"]
    assert isinstance(screen, MockExam)
    assert screen.documents.count() == screen.solutions.count() == 2
    screen.documents.setCurrentIndex(1)
    screen.solutions.setCurrentIndex(1)
    screen.analyse.click()
    qtbot.waitUntil(lambda: screen.job is None)
    assert screen.rows()[0].topic == "beam"
    assert screen.store.summary().count == 0
    cell = screen.table.item(0, 2)
    assert cell is not None
    cell.setText("4,5")
    screen.confirm.click()
    assert screen.store.summary().points == {"RDM": 4.5}
    screen.confirm.click()
    assert screen.store.summary().count == 1
    assert screen.store.summary(set()).count == 0
