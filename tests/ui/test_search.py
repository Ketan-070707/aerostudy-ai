"""Search in the interface: passages in the library and in the palette (fake embedder)."""

import pytest
from pytestqt.qtbot import QtBot

from aerostudy.core.config import AiSettings
from aerostudy.ui.search_controller import EmbedderFactory
from tests.rag.conftest import FakeEmbedder
from tests.ui.conftest import Ui
from tests.ui.test_library_screen import CORPUS, import_and_wait, screen_of


@pytest.fixture
def embedder_factory() -> EmbedderFactory:
    def factory(_settings: AiSettings) -> FakeEmbedder:
        return FakeEmbedder()

    return factory


def indexed(ui: Ui, qtbot: QtBot, *names: str) -> None:
    screen = screen_of(ui)
    import_and_wait(screen, qtbot, [CORPUS / n for n in names])
    search = ui.ctx.search
    qtbot.waitUntil(
        lambda: (
            not search.indexing
            and search.index.stats().passages > 0
            and search.index.pending_vectors("fake-embed:1") == 0
        ),
        timeout=60_000,
    )


def test_library_search_shows_passages_and_opens_the_page(ui: Ui, qtbot: QtBot) -> None:
    indexed(ui, qtbot, "cm_mecanique_solide.pdf", "cours_aero_atmosphere_portance.docx")
    screen = screen_of(ui)
    assert not screen.mode_bar.isVisibleTo(screen)
    screen.search.setText("bras de levier")
    assert screen.mode_bar.isVisibleTo(screen)
    assert screen.passages_mode.isChecked()
    assert screen.list_stack.currentWidget() is screen.passages
    assert screen.passages.list.count() >= 1
    assert screen.passages_mode.text().startswith("Dans le texte (")
    first = screen.passages.list.item(0).text()
    assert first.startswith("cm_mecanique_solide · Page 3")
    qtbot.waitUntil(
        lambda: screen.passages.status.text() == "Classés par mots-clés et par le sens.",
        timeout=30_000,
    )

    screen.passages.list.itemClicked.emit(screen.passages.list.item(0))
    assert screen.tabs.currentWidget() is screen.preview
    assert screen.preview.page_label.text().startswith("Page 3 sur ")

    screen.documents_mode.click()
    assert screen.documents_mode.isChecked()
    assert screen.list_stack.currentWidget() is screen.no_match  # no title matches
    screen.search.setText("bras de levier ")  # the choice stays while searching
    assert screen.documents_mode.isChecked()
    screen.search.clear()
    assert not screen.mode_bar.isVisibleTo(screen)
    assert screen.list_stack.currentWidget() is screen.view


def test_passage_of_a_word_document_scrolls_to_its_section(ui: Ui, qtbot: QtBot) -> None:
    indexed(ui, qtbot, "cours_aero_atmosphere_portance.docx")
    screen = screen_of(ui)
    screen.search.setText("tropopause")
    hits = screen.passages.hits
    assert hits and hits[0].unit_kind == "section"
    screen.open_passage(hits[0])
    selected = screen.preview.text.textCursor().selectedText()
    assert selected == f"— Section {hits[0].unit_ref} —"


def test_filters_apply_to_passages(ui: Ui, qtbot: QtBot) -> None:
    indexed(ui, qtbot, "cm_mecanique_solide.pdf")
    screen = screen_of(ui)
    screen.search.setText("moment")
    assert screen.passages.list.count() > 0
    screen.favorites_only.click()  # no favourite yet
    assert screen.passages_mode.text() == "Dans le texte (0)"
    assert screen.list_stack.currentWidget() is screen.no_match


def test_palette_lists_passages_and_opens_them(ui: Ui, qtbot: QtBot) -> None:
    indexed(ui, qtbot, "cm_mecanique_solide.pdf")
    palette = ui.window.open_palette()
    palette.input.setText("levier")
    results = palette.results()
    assert "passage:0" in results
    titles = [palette.list.item(i).text() for i in range(palette.list.count())]
    assert "Dans tes cours" in titles  # a title, not a choice
    assert "Dans tes cours" not in results
    row = next(
        i
        for i in range(palette.list.count())
        if palette.list.item(i).text() != "Dans tes cours"
        and str(palette.list.item(i).data(256)).startswith("passage:")
    )
    palette.list.setCurrentRow(row)
    assert palette.run_current()
    screen = screen_of(ui)
    assert ui.window.stack.currentWidget() is screen
    assert screen.preview.page_label.text().startswith("Page ")


def test_short_palette_query_does_not_search_courses(ui: Ui, qtbot: QtBot) -> None:
    indexed(ui, qtbot, "cm_mecanique_solide.pdf")
    palette = ui.window.open_palette()
    palette.input.setText("mo")
    assert not any(r.startswith("passage:") for r in palette.results())
