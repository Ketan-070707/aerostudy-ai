"""Search in the student's courses: keywords (SQLite FTS5) and meaning (local embeddings).

* ``sync`` cuts the units of new or changed documents into passages (``chunking``); the
  FTS5 index follows by triggers, so keyword search works at once, even without Ollama.
* ``embed_pending`` computes the missing embeddings with the model chosen in the settings,
  in a background task (``start_indexing``); vectors of another model are dropped.
* ``search`` merges both rankings by Reciprocal Rank Fusion (k = 60) and keeps one passage
  per unit, so the results are distinct pages; superseded versions are left out.
"""

from __future__ import annotations

import logging
import re
import threading
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import numpy as np
from sqlalchemy import delete, func, select, text

from aerostudy.ai.embeddings import EmbeddingError
from aerostudy.core.errors import TaskCancelledError
from aerostudy.database.models import (
    Document,
    DocumentUnit,
    SearchChunk,
    SearchSource,
    SearchVector,
)
from aerostudy.rag.chunking import chunk_text

if TYPE_CHECKING:
    from numpy.typing import NDArray

    from aerostudy.ai.embeddings import Embedder
    from aerostudy.core.tasks import TaskContext, TaskHandle, TaskManager
    from aerostudy.database.engine import Database

_log = logging.getLogger(__name__)

HEADING_KINDS: Final = frozenset({"section", "sheet"})  # their reference is a title
RRF_K: Final = 60  # Cormack et al. 2009: robust default
CANDIDATES: Final = 50  # passages taken from each ranking before the fusion
EMBED_BATCH: Final = 16
SNIPPET_CHARS: Final = 220
MIN_TERM_CHARS: Final = 2
PREFIX_MIN_CHARS: Final = 4  # « moment » also finds « moments »; shorter words stay exact

# Instruction recommended by the model's authors for the query side only (documents are
# embedded as they are). Unknown models get none. Measured in docs/collaboration/TEST_REPORT.md.
QUERY_INSTRUCTIONS: Final[dict[str, str]] = {
    "qwen3-embedding": (
        "Instruct: Given a question from a student, retrieve the course passage that "
        "answers it\nQuery: "
    ),
}

_STOPWORDS_TEXT: Final = """
a à au aux avec c ce ces cet cette d dans de des du elle en est et eux il ils je l la le les
leur lui m ma mais me même mes moi mon n ne nos notre nous on ou où par pas pour qu que quel
quelle quelles quels qui s sa sans se ses son sont sur t ta te tes toi ton tu un une vos
votre vous y comment quoi faut peut être the of and to in is what how which
"""
STOPWORDS: Final = frozenset(_STOPWORDS_TEXT.split())


@dataclass(frozen=True)
class SearchHit:
    document_id: int
    title: str
    original_name: str
    file_kind: str
    unit_kind: str  # "page", "slide", "sheet", "section"
    unit_ref: str  # page number, slide number, sheet name, heading
    chapter: str | None
    chunk_id: int
    text: str
    snippet: str
    score: float
    lexical_rank: int | None  # 1-based, None when not found by keywords
    semantic_rank: int | None  # 1-based, None when not found by meaning (or not available)
    similarity: float | None = None  # cosine with the question (-1 to 1), meaning search only


@dataclass(frozen=True)
class SearchResults:
    query: str
    hits: list[SearchHit]
    semantic_used: bool
    semantic_error: str | None = None  # message key when meaning search was not possible


@dataclass(frozen=True)
class IndexingOutcome:
    documents_cut: int
    passages_embedded: int
    semantic_error: str | None = None  # message key when embeddings could not be computed


@dataclass(frozen=True)
class IndexStats:
    passages: int
    vectors: int  # for the model asked
    documents_waiting: int  # documents whose passages are not cut yet


def query_terms(query: str) -> list[str]:
    """Words of a query that are worth searching (lower case, no stop words, unique)."""
    seen: list[str] = []
    for word in re.findall(r"\w+", query.lower()):
        if len(word) < MIN_TERM_CHARS or word in STOPWORDS or word in seen:
            continue
        seen.append(word)
    return seen


def fts_query(terms: Sequence[str]) -> str:
    """An FTS5 query matching any term (words come from ``\\w+``: nothing to escape)."""
    parts = [f'"{t}"*' if len(t) >= PREFIX_MIN_CHARS else f'"{t}"' for t in terms]
    return " OR ".join(parts)


def query_instruction(model: str) -> str:
    family = model.split(":", 1)[0].lower()
    return QUERY_INSTRUCTIONS.get(family, "")


def fold(text: str) -> str:
    """Lower case without accents, one character for one character (indexes stay valid)."""
    return "".join((unicodedata.normalize("NFD", c)[:1] or c).lower()[:1] or c for c in text)


def snippet(text: str, terms: Sequence[str], width: int = SNIPPET_CHARS) -> str:
    """About ``width`` characters of ``text`` around the first term found."""
    flat = " ".join(text.split())
    if len(flat) <= width:
        return flat
    folded = fold(flat)
    found = [i for t in terms if (i := folded.find(fold(t))) >= 0]
    start = max(0, min(found) - width // 4) if found else 0
    end = min(len(flat), start + width)
    start = max(0, end - width)
    if start > 0:
        space = flat.find(" ", start)
        start = space + 1 if 0 <= space < start + 30 else start
    piece = flat[start:end].strip()
    return ("…" if start > 0 else "") + piece + ("…" if end < len(flat) else "")


def rrf(rankings: Sequence[Sequence[int]], k: int = RRF_K) -> list[tuple[int, float]]:
    """Reciprocal Rank Fusion of several rankings of ids: best first."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))


class SearchIndex:
    def __init__(self, db: Database, now: Callable[[], datetime] = lambda: datetime.now(UTC)):
        self.db = db
        self._now = now
        self._lock = threading.Lock()  # searches and indexing run in worker threads
        self._matrix_key: tuple[str, int, int] | None = None
        self._matrix_ids: NDArray[np.int64] = np.zeros(0, dtype=np.int64)
        self._matrix: NDArray[np.float32] = np.zeros((0, 0), dtype=np.float32)

    # ------------------------------------------------------------------ passages

    def sync(self, cancelled: Callable[[], bool] = lambda: False) -> int:
        """Cut the passages of new or changed documents; returns how many were (re)cut."""
        with self.db.session() as session:
            states = {
                row.document_id: f"{row.n}:{row.size}:{row.ids}"
                for row in session.execute(
                    select(
                        DocumentUnit.document_id,
                        func.count().label("n"),
                        func.coalesce(func.sum(func.length(DocumentUnit.text)), 0).label("size"),
                        func.coalesce(func.sum(DocumentUnit.id), 0).label("ids"),
                    ).group_by(DocumentUnit.document_id)
                )
            }
            known = {  # not dict(result): a Result has keys(), dict() would read it as a mapping
                document_id: digest
                for document_id, digest in session.execute(
                    select(SearchSource.document_id, SearchSource.digest)
                )
            }
            documents = list(session.execute(select(Document.id)).scalars())
        changed = [d for d in documents if known.get(d) != states.get(d, "0:0:0")]
        for document_id in changed:
            if cancelled():
                raise TaskCancelledError("indexing cancelled")
            self._cut(document_id, states.get(document_id, "0:0:0"))
        if changed:
            _log.info("Search passages cut for %d document(s)", len(changed))
        return len(changed)

    def _cut(self, document_id: int, digest: str) -> None:
        with self.db.session() as session:
            units = session.execute(
                select(DocumentUnit)
                .where(DocumentUnit.document_id == document_id)
                .order_by(DocumentUnit.position)
            ).scalars()
            rows = [
                SearchChunk(
                    document_id=document_id,
                    unit_position=unit.position,
                    unit_kind=unit.unit_kind,
                    unit_ref=unit.unit_ref,
                    chapter=unit.chapter,
                    heading=unit.unit_ref if unit.unit_kind in HEADING_KINDS else None,
                    ordinal=ordinal,
                    text=passage,
                )
                for unit in units
                for ordinal, passage in enumerate(chunk_text(unit.text))
            ]
            session.execute(delete(SearchChunk).where(SearchChunk.document_id == document_id))
            session.add_all(rows)
            source = session.get(SearchSource, document_id)
            if source is None:
                session.add(
                    SearchSource(document_id=document_id, digest=digest, indexed_at=self._now())
                )
            else:
                source.digest = digest
                source.indexed_at = self._now()

    def stats(self, model: str = "") -> IndexStats:
        with self.db.session() as session:
            passages = session.scalar(select(func.count()).select_from(SearchChunk)) or 0
            vectors = (
                session.scalar(
                    select(func.count())
                    .select_from(SearchVector)
                    .where(SearchVector.model == model)
                )
                or 0
            )
            documents = session.scalar(select(func.count()).select_from(Document)) or 0
            sources = session.scalar(select(func.count()).select_from(SearchSource)) or 0
        return IndexStats(passages, vectors, max(0, documents - sources))

    # ------------------------------------------------------------------ embeddings

    def pending_vectors(self, model: str) -> int:
        with self.db.session() as session:
            return (
                session.scalar(
                    select(func.count())
                    .select_from(SearchChunk)
                    .outerjoin(
                        SearchVector,
                        (SearchVector.chunk_id == SearchChunk.id) & (SearchVector.model == model),
                    )
                    .where(SearchVector.chunk_id.is_(None))
                )
                or 0
            )

    def embed_pending(
        self,
        embedder: Embedder,
        cancelled: Callable[[], bool] = lambda: False,
        progress: Callable[[int, int], None] = lambda done, total: None,
        batch: int = EMBED_BATCH,
    ) -> int:
        """Compute the missing embeddings, batch by batch (each batch is saved at once, so a
        cancelled or failed run keeps what was done). Returns the number computed."""
        model = embedder.model
        with self.db.session() as session:
            other = session.scalar(
                select(func.count()).select_from(SearchVector).where(SearchVector.model != model)
            )
            if other:
                session.execute(delete(SearchVector).where(SearchVector.model != model))
                _log.info("Dropped %d embedding(s) of another model", other)
            todo = list(
                session.execute(
                    select(
                        SearchChunk.id,
                        SearchChunk.text,
                        SearchChunk.chapter,
                        SearchChunk.heading,
                        Document.title,
                    )
                    .join(Document, Document.id == SearchChunk.document_id)
                    .outerjoin(
                        SearchVector,
                        (SearchVector.chunk_id == SearchChunk.id) & (SearchVector.model == model),
                    )
                    .where(SearchVector.chunk_id.is_(None))
                    .order_by(SearchChunk.id)
                )
            )
        total = len(todo)
        done = 0
        progress(done, total)
        for start in range(0, total, batch):
            if cancelled():
                raise TaskCancelledError("indexing cancelled")
            part = todo[start : start + batch]
            vectors = embedder.embed([_document_text(t, c, h, title) for _, t, c, h, title in part])
            self._store(model, [chunk_id for chunk_id, *_ in part], vectors)
            done += len(part)
            progress(done, total)
        return total

    def _store(self, model: str, chunk_ids: Sequence[int], vectors: Sequence[Sequence[float]]):
        with self.db.session() as session:
            existing = set(
                session.execute(
                    select(SearchChunk.id).where(SearchChunk.id.in_(chunk_ids))
                ).scalars()
            )
            for chunk_id, vector in zip(chunk_ids, vectors, strict=True):
                if chunk_id not in existing:  # document deleted meanwhile
                    continue
                array = _normalised(np.asarray(vector, dtype=np.float32))
                session.merge(
                    SearchVector(
                        chunk_id=chunk_id,
                        model=model,
                        dimensions=int(array.shape[0]),
                        vector=array.astype("<f4").tobytes(),
                    )
                )

    def start_indexing(
        self, tasks: TaskManager, title: str, embedder: Embedder | None
    ) -> TaskHandle[IndexingOutcome]:
        """Cut new passages, then compute their embeddings when a model is available.

        An unavailable Ollama is not a failure of the task: keyword search is ready, and the
        outcome says why meaning search is not (so no error is shown at every retry).
        """

        def run(context: TaskContext) -> IndexingOutcome:
            cut = self.sync(lambda: context.cancelled)
            if embedder is None:
                return IndexingOutcome(cut, 0)

            def report(done: int, total: int) -> None:
                context.report(done / total if total else 1.0, f"{done}/{total}")

            try:
                embedded = self.embed_pending(embedder, lambda: context.cancelled, report)
            except EmbeddingError as exc:
                _log.warning("Embeddings not computed: %s", exc.detail)
                return IndexingOutcome(cut, 0, exc.message_key)
            return IndexingOutcome(cut, embedded)

        return tasks.submit(title, run)

    # ------------------------------------------------------------------ search

    def lexical(self, terms: Sequence[str], limit: int = CANDIDATES) -> list[int]:
        """Passage ids found by keywords, best first (BM25: text, section, chapter)."""
        if not terms:
            return []
        with self.db.session() as session:
            return list(
                session.execute(
                    text(
                        "SELECT rowid FROM search_fts WHERE search_fts MATCH :q "
                        "ORDER BY bm25(search_fts, 1.0, 0.5, 0.8) LIMIT :n"
                    ),
                    {"q": fts_query(terms), "n": limit},
                ).scalars()
            )

    def semantic(self, vector: Sequence[float], model: str, limit: int = CANDIDATES) -> list[int]:
        """Passage ids closest in meaning (cosine), best first."""
        return [chunk for chunk, _ in self.semantic_scored(vector, model, limit)]

    def semantic_scored(
        self, vector: Sequence[float], model: str, limit: int = CANDIDATES
    ) -> list[tuple[int, float]]:
        """Passage ids closest in meaning with their cosine, best first."""
        ids, matrix = self._vectors(model)
        if not len(ids):
            return []
        query = _normalised(np.asarray(vector, dtype=np.float32))
        if matrix.shape[1] != query.shape[0]:
            raise EmbeddingError(
                f"query has {query.shape[0]} dimensions, index {matrix.shape[1]}",
                message_key="search.semantic.failed",
            )
        scores = matrix @ query
        count = min(limit, len(ids))
        best = np.argpartition(-scores, count - 1)[:count]
        best = best[np.argsort(-scores[best])]
        return [(int(ids[i]), float(scores[i])) for i in best]

    def _vectors(self, model: str) -> tuple[NDArray[np.int64], NDArray[np.float32]]:
        with self._lock:
            with self.db.session() as session:
                count, last = session.execute(
                    select(func.count(), func.coalesce(func.sum(SearchVector.chunk_id), 0)).where(
                        SearchVector.model == model
                    )
                ).one()
                key = (model, int(count), int(last))
                if key != self._matrix_key:
                    rows = session.execute(
                        select(SearchVector.chunk_id, SearchVector.vector)
                        .where(SearchVector.model == model)
                        .order_by(SearchVector.chunk_id)
                    )
                    ids: list[int] = []
                    vectors: list[NDArray[np.float32]] = []
                    for chunk_id, blob in rows:
                        ids.append(chunk_id)
                        vectors.append(np.frombuffer(blob, dtype="<f4"))
                    self._matrix_ids = np.asarray(ids, dtype=np.int64)
                    self._matrix = (
                        np.vstack(vectors).astype(np.float32)
                        if vectors
                        else np.zeros((0, 0), dtype=np.float32)
                    )
                    self._matrix_key = key
            return self._matrix_ids, self._matrix

    def search(
        self,
        query: str,
        limit: int = 10,
        embedder: Embedder | None = None,
        keywords: bool = True,
    ) -> SearchResults:
        """The best passages for ``query``, one per unit, from the latest versions only.

        ``keywords=False`` keeps the meaning ranking alone (measurements only).
        """
        terms = query_terms(query)
        lexical = self.lexical(terms) if keywords else []
        semantic: list[int] = []
        similarity: dict[int, float] = {}
        error: str | None = None
        if embedder is not None and query.strip():
            try:
                instruction = query_instruction(embedder.model)
                vector = embedder.embed([instruction + query.strip()])[0]
                scored = self.semantic_scored(vector, embedder.model)
                semantic = [chunk for chunk, _ in scored]
                similarity = dict(scored)
            except EmbeddingError as exc:
                _log.warning("Meaning search not available: %s", exc.detail)
                error = exc.message_key
        fused = rrf([lexical, semantic])
        hits = self._hits(fused, lexical, semantic, terms, limit, similarity)
        return SearchResults(query, hits, semantic_used=bool(semantic), semantic_error=error)

    def _hits(
        self,
        fused: list[tuple[int, float]],
        lexical: list[int],
        semantic: list[int],
        terms: Sequence[str],
        limit: int,
        similarity: dict[int, float] | None = None,
    ) -> list[SearchHit]:
        if not fused:
            return []
        lexical_rank = {chunk: i for i, chunk in enumerate(lexical, start=1)}
        semantic_rank = {chunk: i for i, chunk in enumerate(semantic, start=1)}
        ids = [chunk for chunk, _ in fused]
        with self.db.session() as session:
            superseded = set(
                session.execute(
                    select(Document.previous_version_id).where(
                        Document.previous_version_id.is_not(None)
                    )
                ).scalars()
            )
            rows = {
                chunk.id: (chunk, document)
                for chunk, document in session.execute(
                    select(SearchChunk, Document)
                    .join(Document, Document.id == SearchChunk.document_id)
                    .where(SearchChunk.id.in_(ids))
                )
            }
            hits: list[SearchHit] = []
            seen: set[tuple[int, int]] = set()
            for chunk_id, score in fused:
                found = rows.get(chunk_id)
                if found is None:
                    continue
                chunk, document = found
                unit = (document.id, chunk.unit_position)
                if document.id in superseded or unit in seen:
                    continue
                seen.add(unit)
                hits.append(
                    SearchHit(
                        document_id=document.id,
                        title=document.title,
                        original_name=document.original_name,
                        file_kind=document.file_kind,
                        unit_kind=chunk.unit_kind,
                        unit_ref=chunk.unit_ref,
                        chapter=chunk.chapter,
                        chunk_id=chunk.id,
                        text=chunk.text,
                        snippet=snippet(chunk.text, terms),
                        score=score,
                        lexical_rank=lexical_rank.get(chunk_id),
                        semantic_rank=semantic_rank.get(chunk_id),
                        similarity=(similarity or {}).get(chunk_id),
                    )
                )
                if len(hits) >= limit:
                    break
        return hits


def _document_text(passage: str, chapter: str | None, heading: str | None, title: str) -> str:
    """What is embedded for a passage: its context (title, chapter, section) helps short
    passages."""
    parts = [title, *(p for p in (chapter, heading) if p)]
    head = " — ".join(dict.fromkeys(parts))  # without repeats, in order
    return f"{head}\n{passage}"


def _normalised(vector: NDArray[np.float32]) -> NDArray[np.float32]:
    norm = float(np.linalg.norm(vector))
    if norm == 0.0 or not np.isfinite(norm):
        raise EmbeddingError("embedding has no direction", message_key="search.semantic.failed")
    return (vector / norm).astype(np.float32)
