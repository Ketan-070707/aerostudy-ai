from datetime import UTC, datetime, timedelta
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from pytest import MonkeyPatch
from pytestqt.qtbot import QtBot

from aerostudy.ui.screens.flashcards import FlashcardsScreen
from aerostudy.ui.screens.overview import OverviewScreen
from tests.ui.conftest import Ui


def test_session(ui: Ui, qtbot: QtBot) -> None:
    window = ui.window
    screen = window.screens["flashcards"]
    assert isinstance(screen, FlashcardsScreen)
    deck = screen.store.deck("Maths", "Calcul")
    screen.store.add(deck, "basic", "2+2", "4", datetime.now(UTC))
    window.show()
    qtbot.waitExposed(window)
    window.activateWindow()
    qtbot.waitUntil(window.isActiveWindow)
    QTest.keyClick(window, Qt.Key.Key_8, Qt.KeyboardModifier.ControlModifier)
    qtbot.waitUntil(lambda: window.current_screen == "flashcards")
    assert screen.question.text() == "2+2" and not screen.answer.isVisible()
    QTest.keyClick(screen, Qt.Key.Key_3)
    assert not screen.store.history(deck)
    QTest.keyClick(screen, Qt.Key.Key_Space)
    assert screen.answer.isVisible() and screen.answer.text() == "4"
    QTest.keyClick(screen, Qt.Key.Key_3)
    assert screen.store.history(deck)[0].rating == 3
    assert screen.current is None
    window.show_screen("overview")
    overview = window.screens["overview"]
    assert isinstance(overview, OverviewScreen)
    assert "0" in overview.flash_due.text()
    overview.flash_due.click()
    assert window.current_screen == "flashcards"


def test_mastery_after_recall(ui: Ui, qtbot: QtBot) -> None:
    from PySide6.QtWidgets import QLabel

    screen = ui.window.screens["flashcards"]
    assert isinstance(screen, FlashcardsScreen)
    deck = screen.store.deck("Maths", "Calcul")
    now = datetime.now(UTC)
    first = now - timedelta(days=1)
    screen.store.add(deck, "basic", "2+2", "4", first)
    card = screen.store.next_due(deck, first)
    assert card
    assert screen.store.review(card.id, 1, first) <= now
    before = screen.history_dialog(deck)
    qtbot.addWidget(before)
    assert ui.ctx.t("flash.no_mastery") in [w.text() for w in before.findChildren(QLabel)]
    ui.window.show()
    ui.window.show_screen("flashcards")
    screen.flip()
    screen.rate(3)
    after = screen.history_dialog(deck)
    qtbot.addWidget(after)
    expected = ui.ctx.t("flash.mastery", percent="100", total=1, recent=1)
    assert expected in [w.text() for w in after.findChildren(QLabel)]


def test_create_cloze(ui: Ui, qtbot: QtBot) -> None:
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QLineEdit, QPlainTextEdit

    ui.window.show()
    qtbot.waitExposed(ui.window)
    ui.window.show_screen("flashcards")
    screen = ui.window.screens["flashcards"]
    assert isinstance(screen, FlashcardsScreen)

    def fill_deck() -> None:
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, QDialog)
        subject, chapter = dialog.findChildren(QLineEdit)
        subject.setText("Maths")
        chapter.setText("Calcul")
        dialog.accept()

    QTimer.singleShot(0, fill_deck)
    screen.open_editor(True)

    def fill_card() -> None:
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, QDialog)
        kind = dialog.findChild(QComboBox)
        assert kind is not None
        kind.setCurrentIndex(1)
        front, back = dialog.findChildren(QPlainTextEdit)
        front.setPlainText("2 + […] = 5")
        back.setPlainText("3")
        dialog.accept()

    QTimer.singleShot(0, fill_card)
    screen.add.click()
    assert screen.current and screen.current.kind == "cloze"
    screen.reveal.click()
    assert screen.answer.text() == "3"
    screen.ratings[0].click()
    assert screen.current is None


def test_image_and_formula(ui: Ui, qtbot: QtBot, monkeypatch: MonkeyPatch, tmp_path: Path) -> None:
    from PySide6.QtGui import QImage

    from aerostudy.ui.screens import flashcards

    monkeypatch.setattr(flashcards, "math_available", lambda: False)
    screen = ui.window.screens["flashcards"]
    assert isinstance(screen, FlashcardsScreen)
    deck = screen.store.deck("Maths", "Géométrie")
    image = QImage(24, 24, QImage.Format.Format_RGB32)
    image.fill(Qt.GlobalColor.blue)
    path = tmp_path / "shape.png"
    assert image.save(str(path))
    now = datetime.now(UTC)
    screen.store.add(deck, "image", "Figure ?", "Carré", now, image=path.read_bytes())
    screen.store.add(deck, "formula", "Aire ?", "a^2", now)
    ui.window.show()
    qtbot.waitExposed(ui.window)
    ui.window.show_screen("flashcards")
    assert screen.picture.isVisible() and not screen.picture.pixmap().isNull()
    screen.reveal.click()
    screen.ratings[3].click()
    assert not screen.picture.isVisible()
    screen.reveal.click()
    assert screen.answer.text() == "a^2"
    screen.ratings[1].click()
    assert [r.rating for r in screen.store.history(deck)] == [2, 4]
