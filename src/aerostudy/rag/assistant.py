"""The course assistant: conversations, passages in scope, answer with verified citations.

One answer goes: question → passages of the courses in the conversation's scope (hybrid
search) → passages that fit the context window → numbered prompt → streamed answer → only
the citations of passages really sent are kept → question and answer stored.

When the search finds nothing in scope, the model is not even asked: the answer is « not
found in your courses ». Otherwise the model itself says when the passages do not answer
(``[HORS COURS]``); the best-similarity measurements of lot 2-F show a threshold alone cannot
tell questions of the courses from the others (ADR-026).
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Final, cast

from sqlalchemy import delete, select, update

from aerostudy.ai.embeddings import Embedder
from aerostudy.ai.providers.base import Cancellation, ChatMessage, ChatOptions, Provider, Usage
from aerostudy.ai.providers.ollama import OllamaProvider
from aerostudy.core.errors import TaskCancelledError
from aerostudy.database.engine import Database
from aerostudy.database.models import Conversation, ConversationMessage, Document
from aerostudy.rag.index import PREFIX_MIN_CHARS, SearchHit, SearchIndex, fold, query_terms
from aerostudy.rag.prompting import (
    MAX_PASSAGES,
    Budget,
    CheckedAnswer,
    Passage,
    build_messages,
    check_answer,
    fit_history,
    fit_passages,
    mode,
    tokens,
)

_log = logging.getLogger(__name__)

CANDIDATES: Final = 30  # asked to the search before the scope filter
MAX_QUESTION: Final = 4000  # characters
MAX_TITLE: Final = 80
SCOPES: Final = ("all", "subject", "document")
# Below this cosine, a passage found only by meaning is not relevant. Measured per model on
# tests/fixtures/rag_eval.json (lot 2-F, ADR-026): with bge-m3, questions of the courses
# score 0.48 to 0.74, other questions 0.30 to 0.50. A model not measured gets no threshold:
# its closest passages are sent and the model itself says when they do not answer.
MIN_SIMILARITY: Final[dict[str, float]] = {"bge-m3": 0.45}


def min_similarity(model: str) -> float | None:
    return MIN_SIMILARITY.get(model.removesuffix(":latest"))


def supported(question: str, hits: Sequence[SearchHit], model: str) -> bool:
    """Gate the scoped result set, preserving context around a reliable match.

    On the evaluation corpus bge-m3 reaches 0.495 outside the courses, but
    short exact questions start at 0.484. Require lexical evidence in between.
    Never infer a negative from a missing model or a failed embedding request.
    """
    threshold = min_similarity(model)
    if threshold is None:
        return True
    scores = [h.similarity for h in hits if h.similarity is not None]
    if not scores or max(scores) >= 0.50:
        return True
    terms = {fold(term) for term in query_terms(question)}
    for hit in hits:
        if hit.similarity is None or hit.similarity < threshold or hit.lexical_rank is None:
            continue
        words = set(re.findall(r"\w+", fold(hit.text)))
        matches = sum(
            term in words
            or (len(term) >= PREFIX_MIN_CHARS and any(w.startswith(term) for w in words))
            for term in terms
        )
        if terms and matches >= min(2, len(terms)):
            return True
    return False


def relevant(hit: SearchHit, threshold: float | None) -> bool:
    """Found by keywords, or close enough in meaning."""
    if hit.lexical_rank is not None or threshold is None or hit.similarity is None:
        return True
    return hit.similarity >= threshold


@dataclass(frozen=True)
class Scope:
    kind: str = "all"  # all, subject, document
    value: str = ""  # the subject, or the document id

    @property
    def document_id(self) -> int | None:
        return int(self.value) if self.kind == "document" and self.value.isdigit() else None


@dataclass(frozen=True)
class Citation:
    number: int
    document_id: int
    unit_kind: str
    unit_ref: str
    title: str  # title when answered; shown only if the document no longer exists
    chunk_id: int | None = None


@dataclass(frozen=True)
class MessageInfo:
    id: int
    role: str
    content: str
    citations: list[Citation] = field(default_factory=list[Citation])
    out_of_courses: bool = False
    uncited: bool = False
    removed: list[int] = field(default_factory=list[int])
    stopped: bool = False
    no_passages: bool = False
    model: str = ""
    usage: dict[str, float | int | None] = field(default_factory=dict[str, float | int | None])


@dataclass(frozen=True)
class ConversationInfo:
    id: int
    title: str
    scope: Scope
    mode: str
    updated_at: datetime


@dataclass(frozen=True)
class Selection:
    """Text chosen in the preview (« Expliquer la sélection »)."""

    document_id: int
    unit_kind: str
    unit_ref: str
    text: str


@dataclass(frozen=True)
class Reply:
    message: MessageInfo
    checked: CheckedAnswer | None  # None when the model was not asked
    passages: list[Passage]
    usage: Usage | None


def _now() -> datetime:
    return datetime.now(UTC)


def _loads(text: str) -> object:
    try:
        return json.loads(text)
    except ValueError:
        return None


def _message(row: ConversationMessage) -> MessageInfo:
    raw = _loads(row.citations)
    citations: list[Citation] = []
    if isinstance(raw, list):
        for item in cast("list[object]", raw):
            if isinstance(item, dict):
                c = cast("dict[str, object]", item)
                chunk = c.get("chunk_id")
                citations.append(
                    Citation(
                        int(cast("int", c.get("n", 0))),
                        int(cast("int", c.get("document_id", 0))),
                        str(c.get("unit_kind", "")),
                        str(c.get("unit_ref", "")),
                        str(c.get("title", "")),
                        chunk if isinstance(chunk, int) else None,
                    )
                )
    flags_raw = _loads(row.flags)
    flags = cast("dict[str, object]", flags_raw) if isinstance(flags_raw, dict) else {}
    usage_raw = _loads(row.usage)
    usage = cast("dict[str, float | int | None]", usage_raw) if isinstance(usage_raw, dict) else {}
    removed = flags.get("removed")
    return MessageInfo(
        row.id,
        row.role,
        row.content,
        citations,
        bool(flags.get("out_of_courses")),
        bool(flags.get("uncited")),
        [int(n) for n in cast("list[int]", removed)] if isinstance(removed, list) else [],
        bool(flags.get("stopped")),
        bool(flags.get("no_passages")),
        row.model,
        usage,
    )


class Assistant:
    def __init__(
        self,
        db: Database,
        index: SearchIndex,
        provider: Callable[[], Provider],
        model: Callable[[], str],
        options: Callable[[], ChatOptions],
        embedder: Callable[[], Embedder | None],
        where: Callable[[str, str], str],
    ) -> None:
        self.db = db
        self._index = index
        self._provider = provider  # read at each answer: tests and settings may change it
        self._model = model
        self._options = options
        self._embedder = embedder
        self._where = where  # « Page 3 », « Section 1.1 … » in the interface language
        self.max_passages = MAX_PASSAGES  # fewer passages: the model starts writing sooner

    # ------------------------------------------------------------------ conversations

    def create(self, title: str = "", scope: Scope | None = None, mode_key: str = "") -> int:
        scope = scope or Scope()
        now = _now()
        with self.db.session() as session:
            row = Conversation(
                title=title.strip()[:MAX_TITLE],
                scope_kind=scope.kind if scope.kind in SCOPES else "all",
                scope_value=scope.value[:300],
                mode=mode(mode_key).key,
                created_at=now,
                updated_at=now,
            )
            session.add(row)
            session.flush()
            return row.id

    def conversations(self) -> list[ConversationInfo]:
        with self.db.session() as session:
            rows = session.execute(
                select(Conversation).order_by(
                    Conversation.updated_at.desc(), Conversation.id.desc()
                )
            ).scalars()
            return [
                ConversationInfo(
                    r.id, r.title, Scope(r.scope_kind, r.scope_value), r.mode, r.updated_at
                )
                for r in rows
            ]

    def conversation(self, conversation_id: int) -> ConversationInfo | None:
        return next((c for c in self.conversations() if c.id == conversation_id), None)

    def messages(self, conversation_id: int) -> list[MessageInfo]:
        with self.db.session() as session:
            rows = session.execute(
                select(ConversationMessage)
                .where(ConversationMessage.conversation_id == conversation_id)
                .order_by(ConversationMessage.id)
            ).scalars()
            return [_message(r) for r in rows]

    def set_scope(self, conversation_id: int, scope: Scope) -> None:
        kind = scope.kind if scope.kind in SCOPES else "all"
        with self.db.session() as session:
            session.execute(
                update(Conversation)
                .where(Conversation.id == conversation_id)
                .values(scope_kind=kind, scope_value=scope.value[:300])
            )

    def set_mode(self, conversation_id: int, mode_key: str) -> None:
        with self.db.session() as session:
            session.execute(
                update(Conversation)
                .where(Conversation.id == conversation_id)
                .values(mode=mode(mode_key).key)
            )

    def delete(self, conversation_id: int) -> None:
        with self.db.session() as session:
            session.execute(delete(Conversation).where(Conversation.id == conversation_id))

    def subjects(self) -> list[str]:
        with self.db.session() as session:
            found = session.execute(
                select(Document.subject).where(Document.subject.is_not(None)).distinct()
            ).scalars()
            return sorted({s for s in found if s}, key=str.casefold)

    # ------------------------------------------------------------------ passages

    def _in_scope(self, hits: Sequence[SearchHit], scope: Scope) -> list[SearchHit]:
        if scope.kind == "document":
            return [h for h in hits if h.document_id == scope.document_id]
        if scope.kind == "subject":
            with self.db.session() as session:
                allowed = set(
                    session.execute(
                        select(Document.id).where(Document.subject == scope.value)
                    ).scalars()
                )
            return [h for h in hits if h.document_id in allowed]
        return list(hits)

    def passages(self, question: str, scope: Scope) -> list[Passage]:
        """Candidate passages for a question, best first (not yet cut to the budget)."""
        embedder = self._embedder()
        threshold = min_similarity(embedder.model) if embedder is not None else None
        results = self._index.search(question, CANDIDATES, embedder=embedder)
        scoped = self._in_scope(results.hits, scope)
        if embedder is not None and not supported(question, scoped, embedder.model):
            return []
        return [
            Passage(0, h.document_id, h.title, h.unit_kind, h.unit_ref, h.text, h.chunk_id)
            for h in scoped
            if relevant(h, threshold)
        ]

    # ------------------------------------------------------------------ answer

    def ask(
        self,
        conversation_id: int,
        question: str,
        *,
        selection: Selection | None = None,
        local_profile: str = "",
        online: tuple[Provider, str] | None = None,
        on_text: Callable[[str], None] | None = None,
        cancel: Cancellation | None = None,
    ) -> Reply:
        """Answer a question in a conversation; both are stored. Raises ``ProviderError``
        (the question stays stored) or ``TaskCancelledError`` (the partial answer is kept,
        marked as stopped)."""
        question = question.strip()[:MAX_QUESTION]
        if not question:
            raise ValueError("empty question")
        info = self.conversation(conversation_id)
        if info is None:
            raise KeyError(conversation_id)
        history = [
            ChatMessage("user" if m.role == "user" else "assistant", m.content)
            for m in self.messages(conversation_id)
            if m.content and not m.no_passages
        ]

        def remember_question() -> None:
            self._store(conversation_id, "user", question, title=question)

        if online is None:
            remember_question()
        chosen = mode(info.mode)
        base = self._options()
        options = replace(base, num_predict=chosen.num_predict, temperature=chosen.temperature)
        budget = Budget(
            options.num_ctx,
            chosen.num_predict,
            system=tokens(chosen.instruction) + 260,
            question=tokens(question) + 30,
        )
        candidates = self.passages(question, info.scope)
        if selection is not None:
            chosen_text = Passage(
                0,
                selection.document_id,
                self._title(selection.document_id),
                selection.unit_kind,
                selection.unit_ref,
                selection.text,
            )
            candidates = [chosen_text, *candidates]
        passages = fit_passages(candidates, budget.passages, self.max_passages)
        if not passages:
            if online is not None:
                remember_question()
            message = self._store(
                conversation_id,
                "assistant",
                "",
                flags={"no_passages": True, "out_of_courses": True},
            )
            return Reply(message, None, [], None)
        provider, model = online if online is not None else (self._provider(), self._model())
        kept = fit_history(history, budget.history)
        # Keep course passages and existing exchanges intact, even on an unverified server.
        spare = budget.history - sum(tokens(item.content) + 4 for item in kept)
        extra = ""
        if type(provider) is OllamaProvider and local_profile and len(local_profile) <= 480:
            candidate = "\n\n" + local_profile
            cost = tokens(candidate)
            if cost <= spare:
                extra = candidate
        messages = build_messages(
            question,
            passages,
            kept,
            chosen,
            lambda p: self._where(p.unit_kind, p.unit_ref),
        )

        def show(text: str) -> None:
            if on_text is not None:
                on_text(check_answer(text, passages).text)

        partial: list[str] = [""]

        def keep(text: str) -> None:
            partial[0] = text
            show(text)

        try:
            if type(provider) is OllamaProvider and extra:
                result = provider.chat(
                    model,
                    messages,
                    options=options,
                    on_text=keep,
                    cancel=cancel,
                    local_profile=extra,
                )
            else:
                result = provider.chat(
                    model, messages, options=options, on_text=keep, cancel=cancel
                )
        except TaskCancelledError:
            if partial[0]:
                if online is not None:
                    remember_question()
                checked = check_answer(partial[0], passages)
                self._store_answer(conversation_id, checked, model, None, stopped=True)
            raise
        if online is not None:
            remember_question()
        checked = check_answer(result.text, passages)
        if checked.removed:
            _log.warning("Citations removed (not among the passages sent): %s", checked.removed)
        message = self._store_answer(conversation_id, checked, model, result.usage)
        return Reply(message, checked, passages, result.usage)

    def _title(self, document_id: int) -> str:
        with self.db.session() as session:
            row = session.get(Document, document_id)
            return row.title if row is not None else ""

    def _store_answer(
        self,
        conversation_id: int,
        checked: CheckedAnswer,
        model: str,
        usage: Usage | None,
        stopped: bool = False,
    ) -> MessageInfo:
        citations = [
            {
                "n": p.number,
                "document_id": p.document_id,
                "chunk_id": p.chunk_id,
                "unit_kind": p.unit_kind,
                "unit_ref": p.unit_ref,
                "title": p.title,
            }
            for p in checked.citations
        ]
        flags = {
            "out_of_courses": checked.out_of_courses,
            "uncited": checked.uncited,
            "removed": checked.removed,
            "stopped": stopped,
        }
        usage_json: dict[str, float | int | None] = {}
        if usage is not None:
            usage_json = {
                "prompt_tokens": usage.prompt_tokens,
                "answer_tokens": usage.answer_tokens,
                "first_token_s": usage.first_token_s,
                "total_s": round(usage.total_s, 2),
            }
        return self._store(
            conversation_id,
            "assistant",
            checked.text,
            citations=citations,
            flags=flags,
            model=model,
            usage=usage_json,
        )

    def _store(
        self,
        conversation_id: int,
        role: str,
        content: str,
        *,
        title: str = "",
        citations: object = None,
        flags: object = None,
        model: str = "",
        usage: object = None,
    ) -> MessageInfo:
        now = _now()
        with self.db.session() as session:
            row = ConversationMessage(
                conversation_id=conversation_id,
                role=role,
                content=content,
                citations=json.dumps(citations or [], ensure_ascii=False),
                flags=json.dumps(flags or {}),
                model=model,
                usage=json.dumps(usage or {}),
                created_at=now,
            )
            session.add(row)
            conversation = session.get(Conversation, conversation_id)
            if conversation is not None:
                conversation.updated_at = now
                if title and not conversation.title:
                    conversation.title = " ".join(title.split())[:MAX_TITLE]
            session.flush()
            return _message(row)
