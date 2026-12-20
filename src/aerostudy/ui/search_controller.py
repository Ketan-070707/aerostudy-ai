"""Keeps the search index up to date and runs searches without freezing the interface.

* Indexing is (re)started after every other background task that succeeded (an import, an
  OCR run…), when the embedding settings change and when Ollama comes back. Only one
  indexing task runs at a time; a request during a run starts one more run afterwards.
* ``keywords`` answers at once (FTS5, a few milliseconds) for typing; ``search_async``
  computes the full ranking (keywords + meaning) in a background task and calls back in the
  UI thread, only for the latest query of each channel.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from PySide6.QtCore import QObject, Signal

from aerostudy.ai.embeddings import Embedder, EmbeddingError, OllamaEmbedder
from aerostudy.ai.status import AiState, AiStatus
from aerostudy.core.config import AiSettings, Settings
from aerostudy.core.errors import TaskError
from aerostudy.core.tasks import FINAL_STATES, TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.rag.index import IndexingOutcome, SearchIndex, SearchResults

if TYPE_CHECKING:
    from aerostudy.app.bootstrap import Services
    from aerostudy.ui.ai_status import AiStatusWatcher
    from aerostudy.ui.bridge import EventBridge
    from aerostudy.ui.settings_controller import SettingsController

_log = logging.getLogger(__name__)

EmbedderFactory = Callable[[AiSettings], Embedder]  # raises EmbeddingError when impossible
# Tasks after which documents may have new text (title keys of their TaskManager tasks).
TEXT_TASKS: Final = (
    "library.import_task",
    "task.import_resume",
    "task.ocr_pending",
    "task.restore",
)
RETRY_ERRORS: Final = frozenset({"search.semantic.unavailable", "search.semantic.model_missing"})


def ollama_embedder(settings: AiSettings) -> Embedder:
    return OllamaEmbedder(settings.ollama_url, settings.embedding_model, settings.num_thread)


@dataclass(frozen=True)
class _Search:
    channel: str
    callback: Callable[[SearchResults], None]
    handle: TaskHandle[SearchResults]


class SearchController(QObject):
    changed = Signal()  # passages, vectors or the meaning search state changed

    def __init__(
        self,
        services: Services,
        events: EventBridge,
        settings: SettingsController,
        ai: AiStatusWatcher,
        factory: EmbedderFactory = ollama_embedder,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._services = services
        self._factory = factory
        self._embedder: Embedder | None = None
        self._embedder_key: tuple[str, str, int] | None = None
        self._handle: TaskHandle[IndexingOutcome] | None = None
        self._again = False
        self._searches: dict[int, _Search] = {}
        self._latest: dict[str, int] = {}  # channel -> task id of its latest search
        self.semantic_error: str | None = None
        events.task_finished.connect(self._on_task_finished)
        settings.changed.connect(self._on_settings)
        ai.status_changed.connect(self._on_ai)

    @property
    def index(self) -> SearchIndex:
        return self._services.search

    @property
    def indexing(self) -> bool:
        return self._handle is not None and self._handle.state not in FINAL_STATES

    @property
    def model(self) -> str:
        return self._services.config.settings.ai.embedding_model

    def embedder(self) -> Embedder | None:
        """The embedder of the current settings, or ``None`` (``semantic_error`` says why)."""
        ai = self._services.config.settings.ai
        key = (ai.ollama_url, ai.embedding_model, ai.num_thread)
        if key != self._embedder_key:
            self._embedder_key = key
            try:
                self._embedder = self._factory(ai)
                self.semantic_error = None
            except EmbeddingError as exc:
                self._embedder = None
                self.semantic_error = exc.message_key
        return self._embedder

    # ------------------------------------------------------------------ indexing

    def request(self) -> None:
        if self.indexing:
            self._again = True
            return
        title = self._services.translator.t("task.search_index")
        try:
            self._handle = self.index.start_indexing(self._services.tasks, title, self.embedder())
        except TaskError as exc:  # the application is closing
            _log.debug("Indexing not started: %s", exc)

    def _on_task_finished(self, event: TaskFinished) -> None:
        if event.task_id in self._searches:
            self._on_search_finished(event)
            return
        handle = self._handle
        if handle is not None and event.task_id == handle.task_id:
            self._handle = None
            if event.state is TaskState.SUCCEEDED:
                outcome = handle.result(timeout=0)
                if self._embedder is not None:
                    self.semantic_error = outcome.semantic_error
            self.changed.emit()
            if self._again:
                self._again = False
                self.request()
            return
        t = self._services.translator.t
        if event.state is TaskState.SUCCEEDED and event.title in {t(k) for k in TEXT_TASKS}:
            self.request()  # new or changed text

    def _on_settings(self, old: Settings, new: Settings) -> None:
        a, b = old.ai, new.ai
        if (a.ollama_url, a.embedding_model, a.num_thread) != (
            b.ollama_url,
            b.embedding_model,
            b.num_thread,
        ):
            self._embedder_key = None
            self.request()
            self.changed.emit()

    def _on_ai(self, status: AiStatus) -> None:
        if status.state is AiState.ACTIVE and self.semantic_error in RETRY_ERRORS:
            self.request()

    # ------------------------------------------------------------------ searching

    def keywords(self, query: str, limit: int = 10) -> SearchResults:
        """Keyword results at once (no Ollama call): for live typing."""
        return self.index.search(query, limit)

    def search_async(
        self,
        query: str,
        callback: Callable[[SearchResults], None],
        limit: int = 10,
        channel: str = "default",
    ) -> bool:
        """Full ranking in the background; ``callback`` gets it unless a newer query of the
        same channel was asked meanwhile. Returns ``False`` when there is no meaning search
        to add (the keyword results are then the final ones)."""
        embedder = self.embedder()
        if embedder is None or not query.strip():
            return False

        def run(_context: TaskContext) -> SearchResults:
            return self.index.search(query, limit, embedder=embedder)

        title = self._services.translator.t("task.search")
        handle = self._services.tasks.submit(title, run)
        self._searches[handle.task_id] = _Search(channel, callback, handle)
        self._latest[channel] = handle.task_id
        return True

    def _on_search_finished(self, event: TaskFinished) -> None:
        search = self._searches.pop(event.task_id)
        latest = self._latest.get(search.channel) == event.task_id
        if not latest or event.state is not TaskState.SUCCEEDED:
            return
        results = search.handle.result(timeout=0)
        if results.semantic_error is not None and results.semantic_error != self.semantic_error:
            self.semantic_error = results.semantic_error
            self.changed.emit()
        search.callback(results)
