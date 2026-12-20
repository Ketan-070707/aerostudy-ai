import threading
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from aerostudy.ui.screens.card_transfer import TransferDialog
from aerostudy.ui.screens.flashcards import FlashcardsScreen
from tests.ai.fake_provider import FakeProvider
from tests.ui.conftest import Ui
from tests.ui.test_library_screen import CORPUS, import_and_wait, screen_of


@pytest.fixture
def dialog(ui: Ui, qtbot: QtBot) -> TransferDialog:
    ui.window.show()
    qtbot.waitExposed(ui.window)
    import_and_wait(screen_of(ui), qtbot, [CORPUS / "cm_mecanique_solide.pdf"])
    screen = ui.window.screens["flashcards"]
    assert isinstance(screen, FlashcardsScreen)
    deck = screen.store.deck("A", "B")
    ui.window.show_screen("flashcards")
    obj = TransferDialog(ui.ctx, screen.store, deck, screen)
    qtbot.addWidget(obj)
    obj.show()
    return obj


def test_generate(dialog: TransferDialog, ui: Ui, qtbot: QtBot) -> None:
    fake = FakeProvider(
        chunks=['[{"front":"a","back":"b","source":"fake"},', '{"front":"x","back":"y"}]']
    )
    ui.services.ollama = fake
    assert ui.ctx.settings.update_section("ai", chat_model=fake.installed[0])
    dialog.units.setCurrentIndex(1)
    dialog.generate.click()
    qtbot.waitUntil(lambda: dialog.task is None)
    assert dialog.rows.count() == 2
    assert dialog.store.text_cards(dialog.deck) == []
    assert not dialog.save.isEnabled()
    dialog.rows.item(1).setCheckState(Qt.CheckState.Checked)
    dialog.save.click()
    from datetime import UTC, datetime

    card = dialog.store.next_due(dialog.deck, datetime.now(UTC))
    assert card and card.front == "x" and card.source and "Page 2" in card.source
    assert "fake" not in card.source
    assert len(fake.calls) == 1


def test_cancel(dialog: TransferDialog, ui: Ui, qtbot: QtBot) -> None:
    fake = FakeProvider(gate=threading.Event())
    ui.services.ollama = fake
    assert ui.ctx.settings.update_section("ai", chat_model=fake.installed[0])
    dialog.generate.click()
    qtbot.waitUntil(lambda: bool(fake.calls))
    dialog.stop.click()
    assert fake.gate is not None
    fake.gate.set()
    qtbot.waitUntil(lambda: dialog.task is None)
    assert dialog.rows.count() == 0 and not dialog.store.text_cards(dialog.deck)


def test_file(dialog: TransferDialog, tmp_path: Path) -> None:
    path = tmp_path / "cards.tsv"
    path.write_text("A\tB\nC\tD", encoding="utf8")
    dialog.load_file(path)
    assert dialog.rows.count() == 2
    dialog.select_all.click()
    dialog.save.click()
    assert len(dialog.store.text_cards(dialog.deck)) == 2
    dialog.write_file(path)
    assert path.read_text(encoding="utf8") == "A\tB\nC\tD"
    out = tmp_path / "out.csv"
    dialog.write_file(out)
    assert '"A","B"' in out.read_text(encoding="utf8")


def test_invalid_reply_and_changed_page(dialog: TransferDialog, ui: Ui, qtbot: QtBot) -> None:
    fake = FakeProvider(chunks=["invalid"])
    ui.services.ollama = fake
    assert ui.ctx.settings.update_section("ai", chat_model=fake.installed[0])
    dialog.generate.click()
    qtbot.waitUntil(lambda: dialog.task is None)
    assert dialog.status.text() == ui.ctx.t("flash.bad_reply")
    assert not dialog.save.isEnabled()
    fake.chunks = ['[{"front":"a","back":"b"}]']
    dialog.generate.click()
    qtbot.waitUntil(lambda: dialog.task is None)
    dialog.select_all.click()
    assert dialog.save.isEnabled()
    dialog.units.setCurrentIndex(1)
    assert not dialog.save.isEnabled() and dialog.source is None
    assert not dialog.store.text_cards(dialog.deck)


def test_no_model(dialog: TransferDialog, ui: Ui) -> None:
    fake = FakeProvider()
    ui.services.ollama = fake
    dialog.generate.click()
    assert not fake.calls and dialog.status.text() == ui.ctx.t("flash.local")
