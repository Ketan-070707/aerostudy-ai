"""Capture every screen, light and dark, at 1280x800 and 1920x1080, into ``screenshots/``.

Usage::

    uv run python scripts/screenshots.py            # real Ollama check
    uv run python scripts/screenshots.py --ai-states  # also the badge in each state

The application runs on a throw-away data folder (never ``%APPDATA%\\AeroStudy``) and on
Qt's offscreen platform, so no window appears. With ``--ai-states`` the badge states are
simulated and the file names say so (``ai-<state>``): they are design checks, not facts.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "screenshots"
CORPUS = ROOT / "tests" / "fixtures" / "corpus"
SIZES = ((1280, 800), (1920, 1080))
THEMES = ("light", "dark")


def main() -> int:
    parser = argparse.ArgumentParser(description="Capture every screen in both themes.")
    parser.add_argument("--ai-states", action="store_true", help="capture each AI badge state")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument(
        "--native",
        action="store_true",
        help="real Windows windows instead of offscreen: needed to see KaTeX formulas, "
        "which the offscreen platform cannot draw (windows appear on screen)",
    )
    subset = parser.add_mutually_exclusive_group()
    subset.add_argument("--library-only", action="store_true", help="One local course")
    subset.add_argument("--graph-only", action="store_true", help="Capture only the function graph")
    subset.add_argument("--mechanics-only", action="store_true", help="Capture only mechanics")
    subset.add_argument("--sheets-only", action="store_true", help="Capture revision sheets")
    subset.add_argument("--exercises-only", action="store_true", help="Capture exercises")
    subset.add_argument("--flash-only", action="store_true", help="Capture only flashcards")
    subset.add_argument("--electronics-only", action="store_true", help="Capture only electronics")
    subset.add_argument(
        "--solver-only", action="store_true", help="Capture the scripted answer and solver"
    )
    subset.add_argument("--aero-only", action="store_true", help="Capture only the aeronautics lab")
    parser.add_argument("--flash-model", help="With --flash-only, test a local model on a fixture")
    parser.add_argument(
        "--sheet-exports", type=Path, help="New output folder for the 10-formula fixture"
    )
    parser.add_argument("--quiz-model", help="Local model for one real quiz on the PDF fixture")
    subset.add_argument("--voice-only", action="store_true", help="Dictation with closed mic")
    subset.add_argument("--keys-only", action="store_true", help="Offline credentials dialog")
    subset.add_argument("--planning-only", action="store_true", help="Capture weekly planning")
    subset.add_argument("--grades-only", action="store_true", help="Capture grade book")
    subset.add_argument("--exam-only", action="store_true", help="Capture mock exams")
    args = parser.parse_args()

    data_dir = Path(tempfile.mkdtemp(prefix="aerostudy-screens-"))
    os.environ["AEROSTUDY_DATA_DIR"] = str(data_dir)
    # Relative path: Qt splits platform arguments on ":" (the drive letter would break it).
    if not args.native:
        config = Path(os.path.relpath(ROOT / "tests" / "ui" / "offscreen.json")).as_posix()
        os.environ["QT_QPA_PLATFORM"] = f"offscreen:configfile={config}"

    from PySide6.QtCore import QCoreApplication, Qt
    from PySide6.QtWidgets import QApplication, QWidget

    from aerostudy.ai.status import AiState, AiStatus, check_ollama
    from aerostudy.app import bootstrap
    from aerostudy.app.gui import build_ui
    from aerostudy.exams.papers import Item
    from aerostudy.ui.first_run import PAGES, FirstRunWizard
    from aerostudy.ui.gallery import ComponentGallery
    from aerostudy.ui.moodle_dialog import MoodleDialog
    from aerostudy.ui.science_gallery import ScienceGallery
    from aerostudy.ui.screens import SCREENS
    from aerostudy.ui.screens.aeronautics import AeronauticsScreen
    from aerostudy.ui.screens.card_transfer import TransferDialog
    from aerostudy.ui.screens.course_quiz import CourseQuiz
    from aerostudy.ui.screens.electronics import ElectronicsScreen
    from aerostudy.ui.screens.exam_review import ExamReviewPanel
    from aerostudy.ui.screens.exercises import ExercisesScreen
    from aerostudy.ui.screens.flashcards import FlashcardsScreen
    from aerostudy.ui.screens.grades import GradesScreen
    from aerostudy.ui.screens.library import LibraryScreen
    from aerostudy.ui.screens.maths import MathsScreen
    from aerostudy.ui.screens.mechanics import MechanicsScreen
    from aerostudy.ui.screens.mock_exam import MockExam
    from aerostudy.ui.screens.settings import SECTIONS
    from aerostudy.ui.screens.sheets import SheetsScreen

    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv[:1])
    services = bootstrap.start()
    try:
        if services.startup_backup is not None:
            services.startup_backup.wait(10)
        real = (
            AiStatus(AiState.UNAVAILABLE)
            if args.planning_only or args.keys_only or args.voice_only or args.library_only
            else check_ollama(services.config.settings.ai.ollama_url)
        )
        current = {"status": real}
        if args.library_only:
            from aerostudy.ai.embeddings import Embedder, EmbeddingError
            from aerostudy.core.config import AiSettings

            def offline(_: AiSettings) -> Embedder:
                raise EmbeddingError("Offline capture", message_key="search.semantic.no_model")

            ctx, window = build_ui(app, services, lambda: current["status"], offline)
        else:
            ctx, window = build_ui(app, services, lambda: current["status"])
        ctx.theme.reduce_animations = True
        window.show()

        def refresh(status: AiStatus) -> None:
            current["status"] = status
            ctx.ai.refresh()
            deadline = time.monotonic() + 5
            while ctx.ai.status != status and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(0.01)

        def grab(name: str, widget: QWidget | None = None) -> Path:
            app.processEvents()
            path = args.output / f"{name}.png"
            if not (widget or window).grab().save(str(path)):
                raise RuntimeError(f"could not save {path}")
            return path

        def overlays(theme: str) -> None:
            """Pop-ups are separate windows: each is captured on its own."""
            window.resize(1280, 800)
            window.show_screen(SCREENS[0].screen_id)
            palette = window.open_palette()
            saved.append(grab(f"palette-{theme}", palette))
            palette.input.setText("theme")
            saved.append(grab(f"palette-search-{theme}", palette))
            palette.close()
            help_dialog = window.show_shortcut_help()
            saved.append(grab(f"shortcuts-help-{theme}", help_dialog))
            help_dialog.close()
            window.notification_button.open_panel()
            saved.append(grab(f"notifications-empty-{theme}", window.notification_button.panel))
            window.notification_button.panel.close()
            moodle = MoodleDialog(ctx, window)  # empty: no site, no key, no request
            moodle.resize(600, 420)
            moodle.show()
            saved.append(grab(f"moodle-{theme}", moodle))
            moodle.close()
            for section in SECTIONS[1:]:  # the first one is in the screen captures
                screen = window.open_settings(section)
                if section == "diagnostics":  # wait for the sizes measured in the background
                    rows = screen.diagnostics.data_rows.values
                    deadline = time.monotonic() + 10
                    while rows["total"][1].text() == ctx.t("diag.measuring"):
                        if time.monotonic() > deadline:
                            break
                        app.processEvents()
                        time.sleep(0.01)
                saved.append(grab(f"settings-{section}-{theme}"))
            wizard = FirstRunWizard(ctx)
            wizard.saved = True  # captures only: never write the answers
            wizard.resize(720, 560)
            wizard.show()
            for index, page in enumerate(PAGES):
                wizard.show_page(index)
                saved.append(grab(f"first-run-{page}-{theme}", wizard))
            wizard.close()
            gallery = ComponentGallery(ctx)
            gallery.resize(1280, 800)
            gallery.show()
            saved.append(grab(f"dev-gallery-{theme}", gallery))
            gallery.menu.popup(gallery.mapToGlobal(gallery.rect().center()))
            saved.append(grab(f"dev-context-menu-{theme}", gallery.menu))
            gallery.menu.close()
            gallery.close()
            science = ScienceGallery(ctx.theme, services.translator)
            science.show()
            science.editor.timer.stop()
            science.editor.refresh()
            deadline = time.monotonic() + 8
            while science.editor.view and not science.editor.view.rendered:
                if time.monotonic() > deadline:
                    break
                app.processEvents()
                time.sleep(0.01)
            for width, height in SIZES:
                science.resize(width, height)
                saved.append(grab(f"science-{theme}-{width}x{height}", science))
            science.close()
            science.deleteLater()

        def library_captures() -> None:
            """The library filled with the fictitious corpus (tests/fixtures/corpus)."""
            library = window.screens["library"]
            assert isinstance(library, LibraryScreen)
            library.start_import(
                [CORPUS / "cm_mecanique_solide.pdf"]
                if args.flash_only
                or args.sheets_only
                or args.voice_only
                or args.exercises_only
                or args.library_only
                else [CORPUS]
            )
            deadline = time.monotonic() + 300
            while library.importing and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(0.02)
            app.processEvents()
            deadline = time.monotonic() + 60  # passages cut for the search
            while (ctx.search.indexing or ctx.search.index.stats().passages == 0) and (
                time.monotonic() < deadline
            ):
                app.processEvents()
                time.sleep(0.01)
            if (
                args.solver_only
                or args.library_only
                or args.flash_only
                or args.sheets_only
                or args.voice_only
                or args.exercises_only
            ):
                return
            by_name = {d.original_name: d.id for d in services.library.documents()}
            library.select_document(by_name["cm_mecanique_solide.pdf"])
            library.add_highlight(0, (0.05, 0.05, 0.9, 0.12))
            note_id = library.add_highlight(0, (0.05, 0.13, 0.95, 0.3))
            if note_id is not None:
                services.library.update_annotation_note(note_id, "À relire avant le TD")
            for theme in THEMES:
                ctx.theme.apply(theme)
                for width, height in SIZES:
                    window.resize(width, height)
                    window.show_screen("library")
                    library.set_view("list")
                    library.tabs.setCurrentIndex(0)
                    library.select_document(by_name["cm_mecanique_solide.pdf"])
                    saved.append(grab(f"library-pdf-{theme}-{width}x{height}"))
                    library.tabs.setCurrentWidget(library.annotations)
                    library.select_document(by_name["cm_mecanique_solide.pdf"])
                    saved.append(grab(f"library-annotations-{theme}-{width}x{height}"))
                    library.tabs.setCurrentWidget(library.metadata)
                    library.select_document(by_name["td_statique_corrige.pdf"])
                    saved.append(grab(f"library-info-{theme}-{width}x{height}"))
                    library.tabs.setCurrentIndex(0)
                    library.select_document(by_name["cours_aero_atmosphere_portance.docx"])
                    saved.append(grab(f"library-office-{theme}-{width}x{height}"))
                    library.select_document(by_name["scan_electronique.png"])
                    saved.append(grab(f"library-scan-{theme}-{width}x{height}"))
                    library.set_view("grid")
                    saved.append(grab(f"library-grid-{theme}-{width}x{height}"))
                    library.set_view("list")
                    library.search.setText("introuvable")
                    saved.append(grab(f"library-no-match-{theme}-{width}x{height}"))
                    library.search.setText("bras de levier")
                    saved.append(grab(f"library-passages-{theme}-{width}x{height}"))
                    library.open_passage(library.passages.hits[0])
                    saved.append(grab(f"library-passage-open-{theme}-{width}x{height}"))
                    library.search.clear()
                    if (width, height) == SIZES[0]:
                        palette = window.open_palette()
                        palette.input.setText("portance")
                        saved.append(grab(f"palette-passages-{theme}", palette))
                        palette.close()
                    window.show_screen("overview")
                    saved.append(grab(f"overview-recent-{theme}-{width}x{height}"))
            library.close_report_button.click()

        def assistant_captures() -> None:
            """The assistant on the fictitious corpus. The answer is scripted (no Ollama):
            these captures check the layout, not the model."""
            from aerostudy.ai.providers.base import ChatResult, Usage
            from aerostudy.ui.screens.assistant import AssistantScreen

            class ScriptedProvider:
                name = "scripted"

                def chat(self, model: str, messages: object, **kwargs: object) -> ChatResult:
                    text = (
                        "Le moment d'une force par rapport à un point O vaut "
                        "$M_O = F \\cdot d$, où $d$ est le bras de levier : la distance "
                        "entre O et la droite d'action de la force [1].\n\n"
                        "Il s'exprime en newton-mètre (N·m) [1][2].\n\n"
                        "Exemple avec 12 N et un bras de levier de 0,5 m. $12 \\times 0,5 = 6$."
                    )
                    on_text = kwargs.get("on_text")
                    if callable(on_text):
                        on_text(text)
                    return ChatResult(text, model, Usage(total_s=4.2))

            deadline = time.monotonic() + 60
            while (ctx.search.indexing or not services.search.stats().passages) and (
                time.monotonic() < deadline
            ):
                app.processEvents()
                time.sleep(0.05)
            real_provider = services.ollama
            services.ollama = ScriptedProvider()  # type: ignore[assignment]
            ctx.settings.update_section("ai", chat_model="modele:exemple")
            screen = window.screens["assistant"]
            assert isinstance(screen, AssistantScreen)
            window.resize(*SIZES[0])
            window.show_screen("assistant")
            screen.question.setText("Comment calculer le moment d'une force ?")
            screen.send()
            deadline = time.monotonic() + 30
            while screen.busy and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(0.05)
            chips = screen.messages[-1].chip_buttons if screen.messages else []

            verifier = screen.messages[-1].verifier
            if verifier is None:
                raise RuntimeError("Missing calculation")
            verifier.button.click()
            deadline = time.monotonic() + 15
            while verifier.task and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(0.01)
            if verifier.badge.isHidden():
                raise RuntimeError(verifier.outcome.text())

            def formulas_drawn() -> None:
                # KaTeX draws in its own process; then the fonts settle the height.
                math = screen.messages[-1].math if screen.messages else None
                end = time.monotonic() + 20
                while math is not None and not math.rendered and time.monotonic() < end:
                    app.processEvents()
                    time.sleep(0.05)
                end = time.monotonic() + 2
                while time.monotonic() < end:
                    app.processEvents()
                    time.sleep(0.05)

            for theme in THEMES:
                ctx.theme.apply(theme)
                for width, height in SIZES:
                    window.resize(width, height)
                    window.show_screen("assistant")
                    formulas_drawn()
                    saved.append(grab(f"assistant-answer-{theme}-{width}x{height}"))
                    if chips:
                        screen.open_citation(chips[0][0])
                        saved.append(grab(f"assistant-source-{theme}-{width}x{height}"))
            services.ollama = real_provider

        args.output.mkdir(parents=True, exist_ok=True)
        refresh(real)
        saved: list[Path] = []
        quiz = None
        if args.sheets_only or args.voice_only or args.exercises_only or args.library_only:
            library_captures()
        if args.exercises_only and args.quiz_model:
            assert args.quiz_model in {model.name for model in services.ollama.models()}
            assert ctx.settings.update_section("ai", chat_model=args.quiz_model)
            quiz = CourseQuiz(ctx, window)
            quiz.show()
            quiz.pages.setCurrentIndex(1)
            quiz.start.click()
            deadline = time.monotonic() + 180
            while quiz.job is not None and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(0.02)
            if not quiz.quiz:
                quiz.abort()
                raise RuntimeError(quiz.note.text())
            quiz.choices.setCurrentIndex(0)
            quiz.reveal.click()
            quiz.hide()
        if args.flash_only:
            from datetime import UTC, datetime, timedelta

            library_captures()
            cards = window.screens["flashcards"]
            assert isinstance(cards, FlashcardsScreen)
            deck = cards.store.deck("Mécanique", "Résistance des matériaux")
            cards.store.add(
                deck,
                "basic",
                "Comment exprimer la contrainte normale en traction ?",
                "σ = N / S",  # noqa: RUF001
                datetime.now(UTC),
            )
            cards.store.add(deck, "basic", "Unité SI de la contrainte ?", "Pa", datetime.now(UTC))
            start = datetime.now(UTC) - timedelta(days=2)
            cards.store.add(deck, "basic", "Unité de force ?", "N", start)
            demo_card = cards.store.next_due(deck, start)
            assert demo_card
            due = cards.store.review(demo_card.id, 1, start)
            cards.store.review(demo_card.id, 3, due)
        if args.exercises_only:
            from datetime import UTC, datetime, timedelta

            from aerostudy.revision.training import record

            stamp = datetime.now(UTC)
            for i, code in enumerate(
                ("trig", "trig", "correct", "correct", "correct", "trig", "trig")
            ):
                record(services.database.db, "rotation", code, stamp - timedelta(days=6 - i))
        for theme in THEMES:
            ctx.theme.apply(theme)
            for width, height in SIZES:
                window.resize(width, height)
                for spec in SCREENS:
                    if args.solver_only:
                        continue
                    if args.library_only and spec.screen_id != "library":
                        continue
                    if args.graph_only and spec.screen_id != "maths":
                        continue
                    if args.aero_only and spec.screen_id != "aeronautics":
                        continue
                    if args.mechanics_only and spec.screen_id != "mechanics":
                        continue
                    if args.electronics_only and spec.screen_id != "electronics":
                        continue
                    if args.flash_only and spec.screen_id != "flashcards":
                        continue
                    if args.sheets_only and spec.screen_id != "sheets":
                        continue
                    if args.voice_only and spec.screen_id != "assistant":
                        continue
                    if args.keys_only and spec.screen_id != "settings":
                        continue
                    if args.planning_only and spec.screen_id != "planning":
                        continue
                    if args.grades_only and spec.screen_id != "grades":
                        continue
                    if args.exam_only and spec.screen_id != "mock_exam":
                        continue
                    if args.exercises_only and spec.screen_id != "exercises":
                        continue
                    window.show_screen(spec.screen_id)
                    if args.voice_only:
                        from aerostudy.ui.dictation import Dictation

                        saved.append(grab(f"voice-assistant-{theme}-{width}x{height}"))
                        voice = Dictation(window, ctx)
                        voice.show()
                        saved.append(grab(f"voice-{theme}-{width}x{height}", voice))
                        voice.reject()
                        continue
                    if args.keys_only:
                        from aerostudy.security.credentials import Credentials
                        from aerostudy.ui.api_keys import ApiKeys
                        from aerostudy.ui.screens.settings import SettingsScreen

                        settings = window.screens["settings"]
                        assert isinstance(settings, SettingsScreen)
                        settings.open_section("ai")
                        dialog = ApiKeys(settings, ctx, Credentials(), settings.confirm)
                        dialog.show()
                        saved.append(grab(f"keys-{theme}-{width}x{height}", dialog))
                        dialog.reject()
                        from aerostudy.ui.expenses import Expenses

                        expenses = Expenses(settings, ctx)
                        expenses.show()
                        saved.append(grab(f"expenses-{theme}-{width}x{height}", expenses))
                        expenses.reject()
                        from aerostudy.ai.providers.base import ChatMessage, ChatOptions
                        from aerostudy.ai.providers.online import OpenAIProvider
                        from aerostudy.ui.consent import ConsentDialog, RouteDialog

                        route = RouteDialog(window, ctx)
                        route.provider.setCurrentIndex(1)
                        route.model.setText("modele-demo")
                        route.show()
                        saved.append(grab(f"route-{theme}-{width}x{height}", route))
                        route.reject()
                        sample_provider = OpenAIProvider()
                        messages = (
                            ChatMessage("system", "Cite les passages du cours."),
                            ChatMessage("user", "[1] M = F * d. Comment calculer le moment ?"),
                        )
                        sample_preview = sample_provider.prepare(
                            "modele-demo", messages, ChatOptions()
                        )
                        consent = ConsentDialog(window, ctx, sample_preview)
                        consent.show()
                        saved.append(grab(f"consent-{theme}-{width}x{height}", consent))
                        consent.reject()
                        for section in ("privacy", "diagnostics"):
                            settings.open_section(section)
                            saved.append(grab(f"settings-{section}-{theme}-{width}x{height}"))
                        continue
                    if args.planning_only:
                        from datetime import date, timedelta

                        from aerostudy.revision.slots import Interval
                        from aerostudy.revision.week import Agenda, Booking
                        from aerostudy.ui.screens.planning import Planning, local_start

                        planner = window.screens["planning"]
                        assert isinstance(planner, Planning)
                        monday = date(2026, 12, 14)
                        sessions = tuple(
                            Booking(
                                subject,
                                chapter,
                                local_start(monday + timedelta(days=i), minute, planner.zone),
                                50,
                            )
                            for i, minute, subject, chapter in [
                                (0, 540, "RDM", "Flexion"),
                                (1, 630, "Électronique", "Diodes"),
                                (2, 750, "Flashcards", "Révision"),
                                (3, 570, "Aéro", "Portance"),
                                (4, 660, "Maths", "Matrices"),
                                (5, 750, "RDM", "Torsion"),
                                (0, 720, "Maths", "Intégrales"),
                                (6, 810, "Bilan", "Semaine"),
                            ]
                        )
                        busy = local_start(monday + timedelta(days=2), 540, planner.zone)
                        planner.agenda = Agenda(
                            sessions, (Interval(busy, busy + timedelta(minutes=90)),)
                        )
                        planner.navigate(monday)
                        planner.scroll_initial()
                        saved.append(grab(f"planning-{theme}-{width}x{height}"))
                        from aerostudy.ui.pomodoro import Pomodoro

                        timer = Pomodoro(window, planner.ctx, sessions[0])
                        timer.show()
                        saved.append(grab(f"pomodoro-{theme}-{width}x{height}", timer))
                        timer.close()
                        from dataclasses import replace

                        from aerostudy.grades.book import Book, Entry
                        from aerostudy.ui.screens.grades import GradesScreen
                        from aerostudy.ui.screens.overview import OverviewScreen

                        overview = window.screens["overview"]
                        scores = window.screens["grades"]
                        assert isinstance(overview, OverviewScreen) and isinstance(
                            scores, GradesScreen
                        )
                        from datetime import UTC, datetime

                        from aerostudy.revision.training import record

                        if not overview.training.rows:
                            for code in ("correct", "correct", "trig"):
                                record(
                                    planner.ctx.services.database.db,
                                    "rotation",
                                    code,
                                    datetime.now(UTC),
                                )
                        sample = date.today()
                        planner.agenda = Agenda(
                            tuple(
                                replace(
                                    item,
                                    start=local_start(
                                        sample
                                        + timedelta(
                                            days=item.start.astimezone(planner.zone).weekday() - 5
                                        ),
                                        540 + i * 60,
                                        planner.zone,
                                    ),
                                    done=item.start.astimezone(planner.zone).weekday() < 5,
                                )
                                for i, item in enumerate(sessions)
                            )
                        )
                        scores.book = Book(
                            scores.book.rules,
                            [
                                Entry("RDM", "Partiel", None, sample + timedelta(days=2)),
                                Entry("Maths", "TP", 15, sample),
                            ],
                        )
                        window.show_screen("overview")
                        saved.append(grab(f"dashboard-{theme}-{width}x{height}"))
                        from aerostudy.ui.profile import LearningProfile

                        profile = LearningProfile(
                            window, ctx, window.preferences, planner, overview.training
                        )
                        profile.show()
                        saved.append(grab(f"profile-{theme}-{width}x{height}", profile))
                        profile.close()
                        continue
                    if args.grades_only:
                        from datetime import date

                        from aerostudy.grades.book import Book, Entry

                        grades = window.screens["grades"]
                        assert isinstance(grades, GradesScreen)
                        if not grades.book.entries:
                            demo = [
                                Entry(
                                    "Calcul différentiel",
                                    kind,
                                    value,
                                    date(2026, 10, i + 1),
                                    "Ma211",
                                    state,
                                )
                                for i, (kind, value, state) in enumerate(
                                    (
                                        ("TP", 10, "real"),
                                        ("Partiel", 12, "real"),
                                        ("Devoir sur table", 15, "real"),
                                        ("TP", None, "excused"),
                                        ("Colle", 17, "real"),
                                        ("TP", 16, "future"),
                                    )
                                )
                            ]
                            assert grades.save(Book(grades.book.rules, demo))
                        for index, key in enumerate(("entry", "means", "sim", "progress", "rules")):
                            grades.tabs.setCurrentIndex(index)
                            if index == 2:
                                grades.compute.click()
                            saved.append(grab(f"grades-{key}-{theme}-{width}x{height}"))
                        from aerostudy.grades.imports import Sheet
                        from aerostudy.ui.screens.grade_import import ImportDialog

                        preview = ImportDialog(
                            ctx,
                            Sheet(
                                ["Libellé", "Type", "Note"],
                                [
                                    ["Ma211", "Partiel", "12"],
                                    ["Calcul différentiel", "DS", "15"],
                                    ["Option libre", "TP", "11,5"],
                                ],
                            ),
                            grades.book.rules,
                        )
                        preview.setStyleSheet(grades.tabs.styleSheet())
                        preview.show()
                        saved.append(grab(f"grades-preview-{theme}-{width}x{height}", preview))
                        preview.reject()
                        preview.deleteLater()
                        continue
                    if args.exam_only:
                        exam = window.screens["mock_exam"]
                        assert isinstance(exam, MockExam)
                        exam.tabs.setCurrentIndex(0)
                        exam.populate(
                            [
                                Item("Mécanique", "moment", 5, 6, "Produit vectoriel"),
                                Item("RDM", "beam", 8, 15, "Équilibre des moments"),
                                Item(
                                    "Cours", "mc", 2, 3, "Unités", "Unité de force ?", "N", "N|Pa|J"
                                ),
                                Item(
                                    "Cours",
                                    "open",
                                    5,
                                    6,
                                    "Définition",
                                    "Définir un couple.",
                                    "Moment seul.",
                                ),
                            ]
                        )
                        saved.append(grab(f"exam-plan-{theme}-{width}x{height}"))
                        if not exam.run or exam.run.closed:
                            exam.begin.click()
                            deadline = time.monotonic() + 15
                            while exam.job and time.monotonic() < deadline:
                                app.processEvents()
                                time.sleep(0.02)
                            assert exam.run
                            exam.answer.setPlainText("20 N·m")
                        exam.tabs.setCurrentIndex(1)
                        saved.append(grab(f"exam-active-{theme}-{width}x{height}"))
                        exam.navigate(3)
                        exam.answer.setPlainText("Deux forces opposées.")
                        exam.close_paper()
                        review = exam.review

                        def wait_review(review: ExamReviewPanel) -> None:
                            stop = time.monotonic() + 15
                            while review.job and time.monotonic() < stop:
                                app.processEvents()
                                time.sleep(0.02)
                            assert not review.job

                        wait_review(review)
                        review.points.setValue(2.5)
                        review.save.click()
                        wait_review(review)
                        saved.append(grab(f"exam-review-{theme}-{width}x{height}"))
                        from aerostudy.ui.screens.oral_exam import OralExam

                        spoken = OralExam(review)
                        spoken.show()
                        saved.append(grab(f"exam-spoken-{theme}-{width}x{height}", spoken))
                        spoken.reject()
                        spoken.deleteLater()
                        review.oral.click()
                        review.response.setPlainText("20 N·m")
                        review.check.click()
                        wait_review(review)
                        saved.append(grab(f"exam-viva-{theme}-{width}x{height}"))
                        review.oral.click()
                        continue
                    if args.exercises_only:
                        practice = window.screens["exercises"]
                        assert isinstance(practice, ExercisesScreen)
                        practice.topic.setCurrentIndex(2)
                        practice.seed.setValue(42)
                        practice.timed.setChecked(True)
                        if quiz is not None:
                            quiz.show()
                            saved.append(grab(f"quiz-{theme}-{width}x{height}", quiz))
                            quiz.hide()
                        practice.start.click()
                        for attempt in range(2):
                            deadline = time.monotonic() + 15
                            while practice.task and time.monotonic() < deadline:
                                app.processEvents()
                                time.sleep(0.01)
                            assert practice.active is not None
                            if not attempt:
                                practice.hint.click()
                                practice.response.setText(practice.active.answer)
                                practice.check.click()
                        assert practice.solution.isVisible()
                        window.show_screen("overview")
                        saved.append(grab(f"training-{theme}-{width}x{height}"))
                        window.show_screen("exercises")
                    if args.sheets_only:
                        sheet = window.screens["sheets"]
                        assert isinstance(sheet, SheetsScreen)
                        sheet.tabs.setCurrentIndex(0)
                        sheet.editor.setPlainText(
                            "# Mécanique du solide\n\n## Moment d'une force\n\n"
                            "Le bras de levier est la distance à la droite d'action.\n\n"
                            r"$$M_O=F \cdot d$$"
                            "\n\n*Source · cm_mecanique_solide · Page 2*\n\n"
                            "## Application\n\nPour 12 N et 0,5 m, le moment vaut 6 N·m."
                            "\n\n### Unités\n\nLe moment s'exprime en N·m."
                        )
                        sheet.refresh()
                        for _ in range(60):
                            app.processEvents()
                            time.sleep(0.02)
                        saved.append(grab(f"sheets-preview-{theme}-{width}x{height}"))
                        from aerostudy.ui.dictation import Interruption

                        listener = Interruption(sheet, ctx)
                        listener.show()
                        saved.append(grab(f"interrupt-{theme}-{width}x{height}", listener))
                        listener.reject()
                        sheet.tabs.setCurrentIndex(1)
                        saved.append(grab(f"sheets-map-{theme}-{width}x{height}"))
                        continue
                    if args.flash_only:
                        active = window.screens["flashcards"]
                        assert isinstance(active, FlashcardsScreen)
                        active.reload()
                        active.flip()
                        assert active.answer.isVisible()
                        current_deck = active.selected()
                        assert current_deck is not None
                        history = active.history_dialog(current_deck)
                        history.show()
                        saved.append(grab(f"cards-history-{theme}-{width}x{height}", history))
                        history.reject()
                        history.deleteLater()
                        dialog = TransferDialog(ctx, active.store, current_deck, active)
                        dialog.show()
                        assert dialog.units.count() > 0
                        sample = data_dir / "sample.tsv"
                        sample.write_text(
                            "Moment ?\tForce fois bras de levier.\nUnité du moment ?\tN·m",
                            encoding="utf8",
                        )
                        dialog.load_file(sample)
                        dialog.select_all.click()
                        saved.append(grab(f"cards-import-{theme}-{width}x{height}", dialog))
                        dialog.reject()
                        dialog.deleteLater()
                    if spec.screen_id == "electronics":
                        circuit = window.screens["electronics"]
                        assert isinstance(circuit, ElectronicsScreen)
                        window.sidebar.set_collapsed(False, animate=False)
                        circuit.tabs.setCurrentIndex(3)
                        editor = circuit.editor
                        editor.example.click()
                        deadline = time.monotonic() + 15
                        while editor.timer.isActive() or editor.task:
                            if time.monotonic() > deadline:
                                raise TimeoutError("schematic")
                            app.processEvents()
                            time.sleep(0.01)
                        if not editor.results.text():
                            raise RuntimeError(editor.status.text())
                        for _ in range(5):
                            app.processEvents()
                        saved.append(grab(f"electronics-grid-{theme}-{width}x{height}"))
                        circuit.tabs.setCurrentIndex(2)
                        transient = circuit.transient
                        for kind in range(3):
                            transient.kind.setCurrentIndex(kind)
                            transient.example.click()
                            deadline = time.monotonic() + 25
                            while transient.task:
                                if time.monotonic() > deadline:
                                    raise TimeoutError("step")
                                app.processEvents()
                                time.sleep(0.01)
                            if transient.response is None:
                                raise RuntimeError(transient.status.text())
                            for _ in range(5):
                                app.processEvents()
                            case = transient.kind.currentText()
                            saved.append(grab(f"electronics-{case}-{theme}-{width}x{height}"))
                        circuit.tabs.setCurrentIndex(1)
                        circuit.example.click()
                        deadline = time.monotonic() + 15
                        while circuit.task:
                            if time.monotonic() > deadline:
                                raise TimeoutError("AC")
                            app.processEvents()
                            time.sleep(0.01)
                        if not circuit.equivalent.text():
                            raise RuntimeError(circuit.status.text())
                        for _ in range(5):
                            app.processEvents()
                        saved.append(grab(f"electronics-ac-{theme}-{width}x{height}"))
                        circuit.tabs.setCurrentIndex(0)
                        circuit.reset()
                        saved.append(grab(f"electronics-empty-{theme}-{width}x{height}"))
                        circuit.diode_example.click()
                        deadline = time.monotonic() + 15
                        while circuit.task:
                            if time.monotonic() > deadline:
                                raise TimeoutError("Zener")
                            app.processEvents()
                            time.sleep(0.01)
                        if not circuit.branches.text():
                            raise RuntimeError(circuit.status.text())
                        saved.append(grab(f"electronics-zener-{theme}-{width}x{height}"))
                        circuit.example.click()
                        deadline = time.monotonic() + 15
                        while circuit.task:
                            if time.monotonic() > deadline:
                                raise TimeoutError("electronics")
                            app.processEvents()
                            time.sleep(0.01)
                        if not circuit.equivalent.text():
                            raise RuntimeError(circuit.status.text())
                        for _ in range(5):
                            app.processEvents()
                    if spec.screen_id == "mechanics":
                        lab = window.screens["mechanics"]
                        assert isinstance(lab, MechanicsScreen)
                        window.sidebar.set_collapsed(False, animate=False)
                        for index in range(lab.tabs.count()):
                            lab.tabs.setCurrentIndex(index)
                            if index == 5:
                                panel = lab.strength
                                for shape, case in ((0, 3), (2, 4), (1, 1)):
                                    panel.shape.setCurrentIndex(shape)
                                    panel.case.setCurrentIndex(case)
                                    panel.example.click()
                                    deadline = time.monotonic() + 15
                                    while panel.task:
                                        if time.monotonic() > deadline:
                                            raise TimeoutError("strength")
                                        app.processEvents()
                                        time.sleep(0.01)
                                    if not panel.result.text():
                                        raise RuntimeError(panel.status.text())
                                    for _ in range(5):
                                        app.processEvents()
                                    for label in (panel.result, panel.properties):
                                        if label.height() < label.sizeHint().height():
                                            raise RuntimeError(f"Clipped {panel.mode} results")
                                    name = f"mechanics-{panel.mode}-{theme}-{width}x{height}"
                                    saved.append(grab(name))
                                continue
                            if index == 4:
                                lab.beam.example.click()
                                deadline = time.monotonic() + 15
                                while lab.beam.task:
                                    if time.monotonic() > deadline:
                                        raise TimeoutError("beam")
                                    app.processEvents()
                                    time.sleep(0.01)
                                if not lab.beam.reactions.text():
                                    raise RuntimeError(lab.beam.status.text())
                                saved.append(grab(f"mechanics-beam-{theme}-{width}x{height}"))
                                continue
                            lab.example.click()
                            deadline = time.monotonic() + 15
                            while lab.task:
                                if time.monotonic() > deadline:
                                    raise TimeoutError(lab.mode)
                                app.processEvents()
                                time.sleep(0.01)
                            if not lab.result.text():
                                raise RuntimeError(lab.status.text())
                            saved.append(grab(f"mechanics-{lab.mode}-{theme}-{width}x{height}"))
                    if spec.screen_id == "aeronautics":
                        aero = window.screens["aeronautics"]
                        assert isinstance(aero, AeronauticsScreen)
                        window.sidebar.set_collapsed(False, animate=False)
                        aero.clear_inputs()
                        saved.append(grab(f"aeronautics-empty-{theme}-{width}x{height}"))
                        for index in (*range(1, aero.tabs.count()), 0):
                            aero.tabs.setCurrentIndex(index)
                            aero.example.click()
                            deadline = time.monotonic() + 10
                            while aero.task:
                                if time.monotonic() > deadline:
                                    raise TimeoutError(f"Flight capture timed out: {aero.mode}")
                                app.processEvents()
                                time.sleep(0.01)
                            if any(label.text() == "—" for label in aero.values.values()):
                                raise RuntimeError(aero.status.text())
                            app.processEvents()
                            if index:
                                name = f"aeronautics-{aero.mode}-{theme}-{width}x{height}"
                                saved.append(grab(name))
                    if spec.screen_id == "maths":
                        maths = window.screens["maths"]
                        assert isinstance(maths, MathsScreen)
                        window.sidebar.set_collapsed(False, animate=False)
                        cases = (
                            (maths.calculus, ("derivative", "double", "curve", "ode2")),
                            (maths.tools["functions"], ("complex", "taylor", "trig")),
                            (maths.tools["vectors"], ("curl", "rotate3", "spherical")),
                            (maths.tools["numeric"], ("minimum", "spline")),
                        )
                        for page, kinds in cases:
                            if args.graph_only:
                                break
                            maths.tabs.setCurrentWidget(page)
                            for kind in kinds:
                                page.mode.setCurrentIndex(page.mode.findData(kind))
                                page.example.click()
                                page.run.click()
                                deadline = time.monotonic() + 25
                                while page.task or (page.renderer and not page.renderer.rendered):
                                    if time.monotonic() > deadline:
                                        raise TimeoutError("Calculus capture timed out")
                                    app.processEvents()
                                    time.sleep(0.02)
                                if page.answer is None:
                                    raise RuntimeError(page.status.text())
                                settle = time.monotonic() + 2
                                while time.monotonic() < settle:
                                    app.processEvents()
                                    time.sleep(0.02)
                                saved.append(grab(f"maths-{kind}-{theme}-{width}x{height}"))
                        maths.tabs.setCurrentIndex(0)
                        for case, source in (
                            ("graph", "2sin(x)"),
                            ("matrix", "[2 1; 1 2]"),
                            ("system", "x+y=3; x-y=1"),
                        ):
                            if args.graph_only and case != "graph":
                                continue
                            maths.editor.field.setText(source)
                            maths.editor.timer.stop()
                            maths.editor.refresh()
                            if case == "graph":
                                maths.trace.click()
                            else:
                                maths.compute()
                            deadline = time.monotonic() + 25
                            while (
                                maths.task
                                or maths.graph.job
                                or (maths.editor.view and not maths.editor.view.rendered)
                            ):
                                if time.monotonic() > deadline:
                                    raise TimeoutError("Mathematics capture timed out")
                                app.processEvents()
                                time.sleep(0.01)
                            if case != "graph" and maths.steps.isHidden():
                                raise RuntimeError("Missing Gaussian elimination steps")
                            if case != "graph":
                                maths.steps.next.click()
                            # Wait for the KaTeX fonts and the WebEngine compositor.
                            settle = time.monotonic() + 2
                            while time.monotonic() < settle:
                                app.processEvents()
                                time.sleep(0.02)
                            saved.append(grab(f"maths-{case}-{theme}-{width}x{height}"))
                    if args.graph_only:
                        continue
                    for collapsed in (False, True):
                        window.sidebar.set_collapsed(collapsed, animate=False)
                        suffix = "-collapsed" if collapsed else ""
                        saved.append(grab(f"{spec.screen_id}-{theme}-{width}x{height}{suffix}"))
                window.sidebar.set_collapsed(False, animate=False)
            if not (
                args.graph_only
                or args.library_only
                or args.aero_only
                or args.mechanics_only
                or args.electronics_only
                or args.keys_only
                or args.voice_only
                or args.planning_only
                or args.grades_only
                or args.exam_only
                or args.exercises_only
                or args.flash_only
                or args.sheets_only
                or args.solver_only
            ):
                overlays(theme)
        if not (
            args.graph_only
            or args.library_only
            or args.aero_only
            or args.mechanics_only
            or args.electronics_only
            or args.keys_only
            or args.voice_only
            or args.planning_only
            or args.grades_only
            or args.exam_only
            or args.exercises_only
            or args.flash_only
            or args.sheets_only
        ):
            library_captures()
            assistant_captures()
        if args.sheets_only and args.sheet_exports:
            export_screen = window.screens["sheets"]
            assert isinstance(export_screen, SheetsScreen)
            export_screen.tabs.setCurrentIndex(0)
            content = (CORPUS.parent / "sheet_formulas.md").read_text(encoding="utf8")
            assert content.count("$$") == 20
            export_screen.editor.setPlainText(content)
            args.sheet_exports.mkdir(parents=True, exist_ok=False)
            for ext in (".md", ".docx", ".pdf"):
                target = args.sheet_exports / ("Mecanique" + ext)
                export_screen.output.start(target)
                deadline = time.monotonic() + 45
                while export_screen.output.busy and time.monotonic() < deadline:
                    app.processEvents()
                    time.sleep(0.02)
                assert target.is_file(), export_screen.status.text()
                print(target, target.stat().st_size)
        if args.flash_only and args.flash_model:
            live_screen = window.screens["flashcards"]
            assert isinstance(live_screen, FlashcardsScreen)
            live_deck = live_screen.selected()
            assert live_deck is not None
            assert args.flash_model in {model.name for model in services.ollama.models()}
            assert ctx.settings.update_section("ai", chat_model=args.flash_model)
            live = TransferDialog(ctx, live_screen.store, live_deck, live_screen)
            live.show()
            live.units.setCurrentIndex(1)
            live.generate.click()
            deadline = time.monotonic() + 180
            while live.task is not None and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(0.02)
            saved.append(grab("cards-generated", live))
            if live.task is not None or not live.drafts:
                live.abort()
                raise RuntimeError(live.status.text())
            print("Local proposals:", len(live.drafts))
            assert not live.save.isEnabled()
            live.rows.item(0).setCheckState(Qt.CheckState.Checked)
            live.save.click()
            assert live.result() == 1
            live.deleteLater()
        if args.ai_states:
            window.resize(1280, 800)
            window.show_screen(SCREENS[0].screen_id)
            for theme in THEMES:
                ctx.theme.apply(theme)
                for state in AiState:
                    if state is AiState.CHECKING:
                        continue
                    refresh(AiStatus(state, ("modele:exemple",), "modele:exemple"))
                    saved.append(grab(f"ai-{state.value}-{theme}"))
                # Simulated loss of the local AI: shows the toast and the filled panel.
                for toast in list(window.toast_host.toasts):
                    toast.dismiss()
                refresh(AiStatus(AiState.ACTIVE, ("modele:exemple",)))
                for toast in list(window.toast_host.toasts):
                    toast.dismiss()
                window.notifications.clear()
                refresh(AiStatus(AiState.UNAVAILABLE))
                saved.append(grab(f"ai-lost-toast-{theme}"))
                window.notification_button.open_panel()
                saved.append(grab(f"ai-lost-panel-{theme}", window.notification_button.panel))
                window.notification_button.panel.close()
        ctx.ai.stop()
        ctx.events.close()
        window.close()
        print(
            "Ollama check skipped"
            if args.planning_only or args.keys_only or args.voice_only or args.library_only
            else f"Ollama (real check): {real.state.value}"
        )
        for path in saved:
            print(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path)
    finally:
        services.shutdown()
        shutil.rmtree(data_dir, ignore_errors=True)  # throw-away folder created above
    return 0


if __name__ == "__main__":
    sys.exit(main())
