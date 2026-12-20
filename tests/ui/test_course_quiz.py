import pytest
from pytestqt.qtbot import QtBot
from sqlalchemy import select

from aerostudy.database.models import LearningAttempt
from aerostudy.exams.quiz import parse_quiz
from aerostudy.ui.screens.course_quiz import CourseQuiz
from tests.ai.fake_provider import FakeProvider
from tests.ui.conftest import Ui
from tests.ui.test_library_screen import CORPUS, import_and_wait, screen_of


@pytest.mark.parametrize(
    "text", ["{}", "invalid", '{"question":"Q","answer":"A","choices":["A","A","B"]}']
)
def test_bad(text: str) -> None:
    with pytest.raises(ValueError):
        parse_quiz(text, True)


@pytest.mark.parametrize("mc", [True, False])
def test_course(ui: Ui, qtbot: QtBot, mc: bool) -> None:
    ui.window.show()
    import_and_wait(screen_of(ui), qtbot, [CORPUS / "cm_mecanique_solide.pdf"])
    fake = FakeProvider(
        chunks=[
            '{"question":"Unité du moment ?","answer":"N·m",'
            '"choices":["N","N·m","V"],"reason":"Force fois distance."}'
        ]
    )
    ui.services.ollama = fake
    ui.ctx.settings.update_section("ai", chat_model=fake.installed[0])
    dialog = CourseQuiz(ui.ctx, ui.window)
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.mode.setCurrentIndex(0 if mc else 1)
    dialog.start.click()
    qtbot.waitUntil(lambda: dialog.job is None)
    assert dialog.question.text() == "Unité du moment ?"
    assert not dialog.solution.text()
    assert dialog.answer.isVisible() == (not mc)
    if mc:
        dialog.choices.setCurrentIndex(1)
    else:
        dialog.answer.setPlainText("N·m")
    dialog.reveal.click()
    assert "N·m" in dialog.solution.text()
    assert dialog.source.isVisible()
    dialog.reveal.click()
    with ui.services.database.db.session() as session:
        row = session.scalars(select(LearningAttempt)).one()
        assert row.fraction is None and row.error is None
    dialog.pages.setCurrentIndex(1)
    assert not dialog.solution.text() and not dialog.reveal.isEnabled()


def test_shuffled_distractors() -> None:
    quiz = parse_quiz('{"question":"Q","answer":"A","reason":"R","distractors":["B","C"]}', True)
    assert set(quiz.choices) == {"A", "B", "C"}
    assert quiz.answer == "A"
    extra = parse_quiz(
        '{"question":"Q","answer":"A","reason":"R","distractors":["B","C","D"]}', True
    )
    assert len(extra.choices) == 4
    with pytest.raises(ValueError):
        parse_quiz('{"question":"Q","answer":"A","reason":"R","distractors":["B","A"]}', True)
