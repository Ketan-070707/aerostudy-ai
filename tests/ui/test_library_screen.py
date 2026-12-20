"""Library screen: import (buttons, drop), progress and report, filters, preview, metadata."""

import shutil
import threading
from pathlib import Path

import pytest
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot

from aerostudy.documents.checks import MIB
from aerostudy.documents.library import FileResult, Library
from aerostudy.ui.screens.library import LibraryScreen
from aerostudy.ui.screens.overview import OverviewScreen
from tests.ui.conftest import Ui

CORPUS = Path(__file__).resolve().parents[1] / "fixtures" / "corpus"
PREVIEW_PAGE_WIDTH = 900  # pixels: wide enough for the rendered page


def screen_of(ui: Ui) -> LibraryScreen:
    screen = ui.window.screens["library"]
    assert isinstance(screen, LibraryScreen)
    return screen


def report_shown(screen: LibraryScreen) -> bool:
    return screen.close_report_button.isVisibleTo(screen)


def import_and_wait(screen: LibraryScreen, qtbot: QtBot, paths: list[Path]) -> None:
    assert screen.start_import(paths)
    qtbot.waitUntil(lambda: report_shown(screen), timeout=60_000)


def course_folder(tmp_path: Path, *names: str) -> Path:
    folder = tmp_path / "Mécanique"
    folder.mkdir(exist_ok=True)
    for name in names:
        shutil.copy(CORPUS / name, folder / name)
    return folder


def test_empty_library_invites_to_import(ui: Ui) -> None:
    screen = screen_of(ui)
    ui.window.show_screen("library")
    assert screen.content.currentWidget() is screen.empty
    assert screen.empty.action_button is not None
    assert screen.empty.action_button.text() == "Importer des fichiers"
    assert ui.window.header.title.text() == "Bibliothèque"
    assert "importés et lus sur ton ordinateur" in ui.window.header.subtitle.text()
    assert not screen.subject_filter.isEnabled()


def test_one_document_uses_singular_in_both_languages(ui: Ui, qtbot: QtBot) -> None:
    screen = screen_of(ui)
    ui.window.show_screen("library")
    import_and_wait(screen, qtbot, [CORPUS / "notes_vecteurs.md"])
    assert screen.header_texts()[1] == "1 document stocké sur cet ordinateur"
    ui.services.translator.language = "en"  # Settings normally apply on the next launch.
    assert screen.header_texts()[1] == "1 document stored on this computer"


def test_import_shows_progress_report_and_documents(ui: Ui, qtbot: QtBot, tmp_path: Path) -> None:
    screen = screen_of(ui)
    folder = course_folder(tmp_path, "td_statique_corrige.pdf", "notes_vecteurs.md")
    (folder / "vide.pdf").write_bytes(b"")
    import_and_wait(screen, qtbot, [folder])
    assert screen.progress_label.text() == (
        "Import terminé · Ajouts 2 · Doublons 0 · Refus ou échecs 1"
    )
    assert "vide.pdf" in screen.report_details.text()
    assert screen.import_files_button.isEnabled()
    assert screen.content.currentWidget() is screen.splitter
    assert screen.model.rowCount() == 2
    assert screen.current_document is not None and screen.detail.isVisibleTo(screen)
    ui.window.show_screen("library")
    assert ui.window.header.subtitle.text().startswith("2 documents")

    import_and_wait(screen, qtbot, [folder / "notes_vecteurs.md"])
    assert "Doublons 1" in screen.progress_label.text()
    screen.close_report_button.click()
    assert not screen.progress_card.isVisibleTo(screen)


def test_second_import_is_refused_while_one_runs(
    ui: Ui, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    screen = screen_of(ui)
    release = threading.Event()
    original = Library.import_one

    def slow(self: Library, path: Path, *_args: object, **_kwargs: object) -> FileResult:
        release.wait(10)
        return original(self, path)

    monkeypatch.setattr(Library, "import_one", slow)
    assert screen.start_import([CORPUS / "fiche_thermo.txt"])
    assert screen.importing and not screen.import_files_button.isEnabled()
    assert not screen.start_import([CORPUS / "notes_vecteurs.md"])
    assert "déjà en cours" in screen.progress_label.text()
    screen.cancel_import()
    release.set()
    qtbot.waitUntil(lambda: report_shown(screen), timeout=30_000)
    assert screen.progress_label.text().startswith(("Import annulé", "Import terminé"))


def test_dropping_files_imports_them(ui: Ui, qtbot: QtBot) -> None:
    screen = screen_of(ui)
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(CORPUS / "fiche_thermo.txt"))])
    event = QDropEvent(
        QPointF(10, 10),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    screen.dropEvent(event)
    qtbot.waitUntil(lambda: report_shown(screen), timeout=30_000)
    assert [d.original_name for d in screen.model.rows] == ["fiche_thermo.txt"]


def test_filters_search_and_favorites(ui: Ui, qtbot: QtBot, tmp_path: Path) -> None:
    screen = screen_of(ui)
    folder = course_folder(tmp_path, "td_statique_corrige.pdf", "cm_mecanique_solide.pdf")
    import_and_wait(screen, qtbot, [folder, CORPUS / "fiche_thermo.txt"])
    assert screen.model.rowCount() == 3
    screen.type_filter.setCurrentIndex(screen.type_filter.findData("solution"))
    assert [d.original_name for d in screen.model.rows] == ["td_statique_corrige.pdf"]
    screen.type_filter.setCurrentIndex(0)
    screen.subject_filter.setCurrentIndex(screen.subject_filter.findData("Mécanique"))
    assert screen.model.rowCount() == 2
    screen.subject_filter.setCurrentIndex(0)
    screen.search.setText("thermo")
    assert [d.original_name for d in screen.model.rows] == ["fiche_thermo.txt"]
    screen.search.setText("introuvable")
    assert screen.list_stack.currentWidget() is screen.no_match
    assert not screen.detail.isVisibleTo(screen)
    screen.search.clear()
    first = screen.model.rows[0].id
    assert screen.select_document(first)
    screen.favorite_button.click()
    screen.favorites_only.click()
    assert [d.id for d in screen.model.rows] == [first]
    assert screen.model.data(screen.model.index(0)).startswith("★ ")  # type: ignore[union-attr]
    screen.favorites_only.click()
    screen.grid_button.click()
    assert screen.view.viewMode() is screen.view.ViewMode.IconMode
    screen.list_button.click()
    assert screen.view.viewMode() is screen.view.ViewMode.ListMode


def test_select_clears_filters_that_hide_the_document(ui: Ui, qtbot: QtBot, tmp_path: Path) -> None:
    screen = screen_of(ui)
    import_and_wait(screen, qtbot, [CORPUS / "fiche_thermo.txt", CORPUS / "notes_vecteurs.md"])
    thermo = next(d.id for d in screen.model.rows if d.original_name == "fiche_thermo.txt")
    screen.search.setText("vecteurs")
    assert screen.select_document(thermo)
    assert screen.search.text() == "" and screen.current_document == thermo
    assert not screen.select_document(999)


def test_metadata_proposal_then_validation(ui: Ui, qtbot: QtBot, tmp_path: Path) -> None:
    screen = screen_of(ui)
    folder = course_folder(tmp_path, "td_statique_corrige.pdf")
    import_and_wait(screen, qtbot, [folder])
    form = screen.metadata
    assert form.proposal.isVisibleTo(form)
    assert form.subject.currentText() == "Mécanique"
    assert form.doc_type.currentData() == "solution"
    assert form.save_button.text() == "Valider le classement"
    form.title.setText(" ")
    form.save_button.click()
    assert form.error.isVisibleTo(form) and form.error.text() == "Le titre ne peut pas être vide."
    form.title.setText("TD 3 — statique")
    form.chapter.setEditText("Équilibre")
    form.has_date.setChecked(True)
    form.save_button.click()
    document = ui.services.library.document(screen.current_document or 0)
    assert document is not None and document.metadata_confirmed
    assert (document.title, document.chapter) == ("TD 3 — statique", "Équilibre")
    assert document.doc_date is not None
    assert not form.proposal.isVisibleTo(form) and form.save_button.text() == "Enregistrer"
    assert screen.detail_title.text() == "TD 3 — statique"
    assert screen.chapter_filter.findData("Équilibre") > 0


def test_scan_without_ocr_engine(ui: Ui, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ui.services.library, "_ocr_finder", lambda: None)
    screen = screen_of(ui)
    import_and_wait(screen, qtbot, [CORPUS / "scan_electronique.png"])
    screen.select_document(screen.model.rows[0].id)
    assert screen.preview.stack.currentWidget() is screen.preview.image_scroll
    assert screen.preview.note.text() == ui.ctx.t("library.preview.needs_ocr")
    assert "OCR" in screen.preview.note.text()


def test_previews(ui: Ui, qtbot: QtBot) -> None:
    screen = screen_of(ui)
    names = ["cm_mecanique_solide.pdf", "notes_vecteurs.md", "fiche_thermo.txt"]
    names += ["cours_aero_atmosphere_portance.docx", "scan_electronique.png"]
    import_and_wait(screen, qtbot, [CORPUS / n for n in names])
    by_name = {d.original_name: d.id for d in screen.model.rows}
    preview = screen.preview

    screen.select_document(by_name["cm_mecanique_solide.pdf"])
    assert preview.stack.currentWidget() is preview.image_scroll
    pixmap = preview.image.pixmap()
    assert pixmap is not None and not pixmap.isNull()
    assert preview.page_label.text().startswith("Page 1 sur ")
    preview.next_button.click()
    assert preview.page_label.text().startswith("Page 2 sur ")
    assert preview.previous_button.isEnabled()
    assert not preview.external_button.isVisibleTo(preview)

    screen.select_document(by_name["notes_vecteurs.md"])
    assert preview.stack.currentWidget() is preview.markdown
    assert not preview.markdown.openLinks()

    screen.select_document(by_name["fiche_thermo.txt"])
    assert preview.stack.currentWidget() is preview.text
    assert "thermo" in preview.text.toPlainText().casefold()

    screen.select_document(by_name["cours_aero_atmosphere_portance.docx"])
    assert preview.external_button.isVisibleTo(preview)
    assert "— Section " in preview.text.toPlainText()
    assert "mise en page" in preview.note.text()

    screen.select_document(by_name["scan_electronique.png"])
    assert preview.stack.currentWidget() is preview.image_scroll
    # Read by Tesseract when it is installed, waiting for it otherwise (CI): said either way.
    assert "OCR" in preview.note.text()


def test_open_external_uses_a_read_only_copy(
    ui: Ui, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    screen = screen_of(ui)
    import_and_wait(screen, qtbot, [CORPUS / "cours_aero_atmosphere_portance.docx"])
    opened: list[QUrl] = []

    def open_url(url: QUrl) -> bool:
        opened.append(url)
        return True

    monkeypatch.setattr("aerostudy.ui.screens.library.QDesktopServices.openUrl", open_url)
    screen.open_button.click()
    assert len(opened) == 1
    path = Path(opened[0].toLocalFile())
    assert ".opened" in path.parts and path.suffix == ".docx"
    assert path != ui.services.library.stored_path(screen.current_document or 0)


def test_delete_asks_first(ui: Ui, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    screen = screen_of(ui)
    import_and_wait(screen, qtbot, [CORPUS / "fiche_thermo.txt"])
    answers = [False, True]  # Cancel, then Yes

    def question(*_args: object) -> bool:
        return answers.pop(0)

    monkeypatch.setattr("aerostudy.ui.screens.library.confirm", question)
    screen.delete_button.click()
    assert screen.model.rowCount() == 1
    screen.delete_button.click()
    assert ui.services.library.documents() == []
    assert screen.content.currentWidget() is screen.empty


def test_recent_documents_on_the_overview(ui: Ui, qtbot: QtBot) -> None:
    overview = ui.window.screens["overview"]
    assert isinstance(overview, OverviewScreen)
    assert overview.recent_empty.isVisibleTo(overview)
    overview.recent_library.click()
    assert ui.window.current_screen == "library"
    screen = screen_of(ui)
    import_and_wait(screen, qtbot, [CORPUS / "fiche_thermo.txt", CORPUS / "notes_vecteurs.md"])
    assert not overview.recent_empty.isVisibleTo(overview)
    buttons = overview.recent_buttons
    assert len(buttons) == 2
    ui.window.show_screen("overview")
    target = ui.services.library.recent(5)[1].id
    buttons[1].click()
    assert ui.window.current_screen == "library" and screen.current_document == target


def test_max_import_size_follows_the_settings(ui: Ui) -> None:
    library = ui.services.library
    assert library.limits.max_file_bytes == 200 * MIB
    assert ui.ctx.settings.update_section("data", import_max_mb=5)
    assert library.limits.max_file_bytes == 5 * MIB


def test_markdown_preview_loads_nothing_it_refers_to(ui: Ui, tmp_path: Path) -> None:
    from PIL import Image
    from PySide6.QtGui import QTextDocument

    from aerostudy.ui.screens.library import InertDocument, SafeTextBrowser

    picture = tmp_path / "secret.png"
    Image.new("RGB", (40, 40), "red").save(picture)
    url = QUrl.fromLocalFile(str(picture)).toString()
    browser = SafeTextBrowser("[image non affichée]")
    text = "# Notes\n\nVoir ![schéma](" + url + ") ici.\n\n[lien](https://example.org)"
    browser.show_markdown(text)
    document = browser.document()
    assert isinstance(document, InertDocument)
    browser.resize(400, 300)
    document.size()  # layout: this is when Qt would read the picture
    assert document.refused == 0  # nothing even asked for
    resource = document.resource(QTextDocument.ResourceType.ImageResource, QUrl(url))
    assert resource is None and document.refused == 1  # asked on purpose: refused
    assert "Voir [image non affichée] ici." in document.toPlainText()
    assert not browser.openLinks() and not browser.openExternalLinks()
    assert browser.searchPaths() == []


def test_markdown_preview_in_the_library_strips_pictures(
    ui: Ui, qtbot: QtBot, tmp_path: Path
) -> None:
    from PIL import Image

    picture = tmp_path / "secret.png"
    Image.new("RGB", (40, 40), "red").save(picture)
    note = tmp_path / "note.md"
    url = QUrl.fromLocalFile(str(picture)).toString()
    note.write_text("# Note\n\n![x](" + url + ")", encoding="utf-8")
    screen = screen_of(ui)
    import_and_wait(screen, qtbot, [note])
    assert screen.preview.stack.currentWidget() is screen.preview.markdown
    assert "[image non affichée]" in screen.preview.markdown.toPlainText()


def test_markdown_preview_never_interprets_html(ui: Ui, tmp_path: Path) -> None:
    from PySide6.QtGui import QTextFormat

    from aerostudy.ui.screens.library import InertDocument, SafeTextBrowser

    url = QUrl.fromLocalFile(str(tmp_path / "fond.png")).toString()
    html = (
        '<table background="' + url + '"><tr><td>a</td></tr></table>\n\n'
        '<div style="background-image:url(' + url + ')">b</div>\n\n<img src="' + url + '">'
    )
    browser = SafeTextBrowser("[image non affichée]")
    browser.resize(400, 300)
    browser.show_markdown("# Note\n\n" + html)
    document = browser.document()
    assert isinstance(document, InertDocument)
    document.size()
    assert document.refused == 0
    assert "<table background=" in document.toPlainText()  # shown as text, not used
    block = document.begin()
    while block.isValid():
        assert not block.blockFormat().hasProperty(QTextFormat.Property.BackgroundImageUrl)
        block = block.next()


def test_highlight_by_dragging_on_a_pdf_page(ui: Ui, qtbot: QtBot) -> None:
    from PySide6.QtCore import QPoint

    screen = screen_of(ui)
    import_and_wait(screen, qtbot, [CORPUS / "cm_mecanique_solide.pdf"])
    preview = screen.preview
    assert preview.highlight_button.isVisibleTo(preview)
    assert screen.annotations.empty.isVisibleTo(screen.annotations)
    view = preview.image
    view.resize(PREVIEW_PAGE_WIDTH, view.height())
    page = view.page_rect()
    assert page.width() > 0

    # Without highlight mode, dragging does nothing.
    start = QPoint(page.left() + int(0.05 * page.width()), int(0.05 * page.height()))
    end = QPoint(page.left() + int(0.9 * page.width()), int(0.12 * page.height()))
    QTest.mousePress(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    QTest.mouseMove(view, end)
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, end)
    document_id = screen.current_document or 0
    assert ui.services.library.annotations(document_id) == []

    preview.highlight_button.click()
    assert preview.highlight_button.isChecked()
    QTest.mousePress(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    QTest.mouseMove(view, end)
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, end)
    items = ui.services.library.annotations(document_id)
    assert len(items) == 1 and items[0].quote.startswith("Mécanique du solide")
    assert screen.annotations.list.count() == 1
    assert "p. 1" in screen.annotations.list.item(0).text()

    # A tiny drag is a slip, not an area.
    QTest.mousePress(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    QTest.mouseRelease(
        view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start + QPoint(2, 2)
    )
    assert len(ui.services.library.annotations(document_id)) == 1

    # Out of highlight mode, a click on the highlight opens it in the Annotations tab.
    preview.highlight_button.click()
    rect = view.to_page(items[0].rects[0]).center().toPoint()
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, rect)
    assert screen.tabs.currentWidget() is screen.annotations
    assert screen.annotations.current is not None
    assert screen.annotations.current.id == items[0].id


def test_annotation_note_and_deletion(
    ui: Ui, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    screen = screen_of(ui)
    import_and_wait(screen, qtbot, [CORPUS / "cm_mecanique_solide.pdf"])
    document_id = screen.current_document or 0
    annotation_id = screen.add_highlight(0, (0.05, 0.05, 0.9, 0.12))
    assert annotation_id is not None
    panel = screen.annotations
    panel.note.setPlainText("  Définition à connaître  ")
    panel.save_button.click()
    assert ui.services.library.annotations(document_id)[0].note == "Définition à connaître"
    assert "Définition à connaître" in panel.list.item(0).text()

    screen.tabs.setCurrentWidget(panel)
    panel.go_button.click()
    assert screen.tabs.currentWidget() is screen.preview
    assert screen.preview.image.selected_id == annotation_id

    answers = [False, True]  # Cancel, then Yes

    def question(*_args: object) -> bool:
        return answers.pop(0)

    monkeypatch.setattr("aerostudy.ui.screens.library.confirm", question)
    panel.delete_button.click()
    assert len(ui.services.library.annotations(document_id)) == 1
    panel.delete_button.click()
    assert ui.services.library.annotations(document_id) == []
    assert panel.empty.isVisibleTo(panel)


def test_only_pdfs_can_be_highlighted(ui: Ui, qtbot: QtBot) -> None:
    screen = screen_of(ui)
    import_and_wait(screen, qtbot, [CORPUS / "notes_vecteurs.md"])
    assert not screen.preview.highlight_button.isVisibleTo(screen.preview)
    assert screen.annotations.empty.text() == (
        "Les annotations sont disponibles pour les PDF uniquement."
    )


def test_failed_highlight_is_explained(
    ui: Ui, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    screen = screen_of(ui)
    import_and_wait(screen, qtbot, [CORPUS / "cm_mecanique_solide.pdf"])
    shown: list[str] = []

    def warning(_parent: object, _title: str, text: str) -> None:
        shown.append(text)

    def broken(*_args: object) -> None:
        raise OSError("disk")

    monkeypatch.setattr("aerostudy.ui.screens.library.QMessageBox.warning", warning)
    monkeypatch.setattr("aerostudy.ui.screens.library.select_text", broken)
    assert screen.add_highlight(0, (0.1, 0.1, 0.2, 0.2)) is None
    assert shown and "journal" in shown[0]


def test_document_text_is_never_read_as_html(ui: Ui, qtbot: QtBot) -> None:
    from aerostudy.documents.preview import Selection
    from aerostudy.ui.components import plain_tip

    screen = screen_of(ui)
    import_and_wait(screen, qtbot, [CORPUS / "cm_mecanique_solide.pdf"])
    document_id = screen.current_document or 0
    quote = '<img src="file:///C:/secret.png"> <b>gras</b>'
    annotation_id = ui.services.library.add_annotation(
        document_id, 0, Selection(quote, ((0.1, 0.1, 0.2, 0.2),))
    )
    screen.show_annotation(annotation_id)
    assert screen.annotations.quote.text() == "« " + quote + " »"
    shown = (
        screen.annotations.quote,
        screen.detail_title,
        screen.metadata.facts,
        screen.report_details,
        screen.preview.note,
    )
    assert all(label.textFormat() == Qt.TextFormat.PlainText for label in shown)
    assert plain_tip("<b>x</b>") == "<p style='white-space:pre'>&lt;b&gt;x&lt;/b&gt;</p>"


def test_search_without_embedding_model_says_why(ui: Ui, qtbot: QtBot) -> None:
    screen = screen_of(ui)
    import_and_wait(screen, qtbot, [CORPUS / "cm_mecanique_solide.pdf"])
    qtbot.waitUntil(lambda: not ui.ctx.search.indexing, timeout=60_000)
    screen.search.setText("levier")
    assert screen.passages.list.count() > 0  # keywords work without Ollama
    assert "Paramètres > IA locale" in screen.passages.status.text()
