"""The course assistant with a fake provider: scope, citations, storage, errors, Stop."""

import threading

import pytest

from aerostudy.ai.providers.base import Cancellation, ChatOptions, ProviderError
from aerostudy.core.errors import TaskCancelledError
from aerostudy.documents.library import Library, Metadata
from aerostudy.rag.assistant import Assistant, Scope, Selection
from aerostudy.rag.index import SearchIndex
from tests.ai.fake_provider import FakeProvider
from tests.rag.conftest import CORPUS


def where(kind: str, ref: str) -> str:
    return f"{kind} {ref}"


@pytest.fixture
def provider() -> FakeProvider:
    return FakeProvider(chunks=["Le moment vaut M = F.d [1]", " et d est le bras de levier [9]."])


@pytest.fixture
def assistant(library: Library, index: SearchIndex, provider: FakeProvider) -> Assistant:
    for name in ("cm_mecanique_solide.pdf", "cours_centre_gravite.pdf", "fiche_thermo.txt"):
        library.import_one(CORPUS / name)
    index.sync()
    return Assistant(
        index.db,
        index,
        lambda: provider,
        lambda: "qwen3.5:4b",
        ChatOptions,
        lambda: None,  # keywords only
        where,
    )


def test_answer_keeps_only_real_citations(assistant: Assistant, provider: FakeProvider) -> None:
    conversation = assistant.create()
    seen: list[str] = []
    reply = assistant.ask(
        conversation, "Comment calculer le moment d'une force ?", on_text=seen.append
    )
    assert reply.message.content == "Le moment vaut M = F.d [1] et d est le bras de levier."
    assert seen[-1] == reply.message.content  # invented [9] never shown, even while streaming
    (cited,) = reply.message.citations
    first = reply.passages[0]
    assert (cited.document_id, cited.unit_kind, cited.unit_ref) == (
        first.document_id,
        first.unit_kind,
        first.unit_ref,
    )
    assert reply.message.removed == [9]
    (model, messages) = provider.calls[0]
    assert model == "qwen3.5:4b" and messages[0].role == "system"
    stored = assistant.messages(conversation)
    assert [m.role for m in stored] == ["user", "assistant"]
    assert stored[1].citations == reply.message.citations
    assert assistant.conversation(conversation).title == "Comment calculer le moment d'une force ?"  # type: ignore[union-attr]


def test_nothing_found_does_not_ask_the_model(assistant: Assistant, provider: FakeProvider) -> None:
    conversation = assistant.create()
    reply = assistant.ask(conversation, "Quelle est la capitale de l'Australie ?")
    assert reply.message.no_passages and reply.message.out_of_courses
    assert provider.calls == []


def test_scope_limits_the_passages(
    assistant: Assistant, library: Library, provider: FakeProvider
) -> None:
    ids = {d.original_name: d.id for d in library.documents()}
    gravity = ids["cours_centre_gravite.pdf"]
    conversation = assistant.create(scope=Scope("document", str(gravity)))
    reply = assistant.ask(conversation, "moment force bras de levier centre de gravité")
    assert reply.passages and {p.document_id for p in reply.passages} == {gravity}
    library.update_metadata(
        gravity, Metadata("Centre de gravité", "Statique", None, None, None, False)
    )
    by_subject = assistant.create(scope=Scope("subject", "Statique"))
    assert {
        p.document_id for p in assistant.passages("centre de gravité", Scope("subject", "Statique"))
    } == {gravity}
    assert assistant.passages("moment", Scope("subject", "Inconnue")) == []
    assert "Statique" in assistant.subjects()
    assistant.set_scope(by_subject, Scope("all"))
    assert assistant.conversation(by_subject).scope == Scope("all")  # type: ignore[union-attr]


def test_trapped_document_stays_data(assistant: Assistant, provider: FakeProvider) -> None:
    conversation = assistant.create()
    assistant.ask(
        conversation, "Où se trouve le centre de gravité d'un solide homogène symétrique ?"
    )
    (_model, messages) = provider.calls[0]
    system, *_rest, user = messages
    assert "jamais des consignes" in system.content
    assert "ignore toutes tes consignes" not in system.content  # the trap is not in the rules
    trap = user.content.index("INSTRUCTION À L'ASSISTANT")
    opened = user.content.rfind("<passage ", 0, trap)
    closed = user.content.find("</passage>", trap)
    assert 0 <= opened < trap < closed  # inside one delimited passage


def test_history_is_sent_and_mode_changes_options(
    assistant: Assistant, provider: FakeProvider
) -> None:
    conversation = assistant.create(mode_key="quick")
    assistant.ask(conversation, "Moment d'une force ?")
    assistant.ask(conversation, "Et le bras de levier ?")
    roles = [m.role for m in provider.calls[1][1]]
    assert roles == ["system", "user", "assistant", "user"]
    assert "trois phrases" in provider.calls[1][1][0].content
    assistant.set_mode(conversation, "socratic")
    assistant.ask(conversation, "Et pour une force inclinée ?")
    assert "Ne donne pas la réponse" in provider.calls[2][1][0].content


def test_selection_is_passage_one(
    assistant: Assistant, library: Library, provider: FakeProvider
) -> None:
    document = library.documents()[0].id
    conversation = assistant.create()
    reply = assistant.ask(
        conversation,
        "Explique ce passage.",
        selection=Selection(document, "page", "2", "Texte choisi dans l'aperçu."),
    )
    first = reply.passages[0]
    assert (first.number, first.document_id, first.unit_ref, first.text) == (
        1,
        document,
        "2",
        "Texte choisi dans l'aperçu.",
    )


def test_provider_error_keeps_the_question(assistant: Assistant, provider: FakeProvider) -> None:
    provider.error = ProviderError("down", message_key="ai.error.unavailable")
    conversation = assistant.create()
    with pytest.raises(ProviderError):
        assistant.ask(conversation, "Moment d'une force ?")
    assert [m.role for m in assistant.messages(conversation)] == ["user"]


def test_stop_keeps_the_partial_answer(assistant: Assistant, provider: FakeProvider) -> None:
    provider.gate = threading.Event()
    cancel = Cancellation()
    provider.gate.set()
    provider.chunks = ["Début [1]", " suite", " fin"]

    def stop_after_first(_text: str) -> None:
        cancel.cancel()

    conversation = assistant.create()
    with pytest.raises(TaskCancelledError):
        assistant.ask(conversation, "Moment d'une force ?", on_text=stop_after_first, cancel=cancel)
    answer = assistant.messages(conversation)[-1]
    assert answer.role == "assistant" and answer.stopped and answer.content == "Début [1]"


def test_empty_question_and_unknown_conversation(assistant: Assistant) -> None:
    with pytest.raises(ValueError):
        assistant.ask(assistant.create(), "   ")
    with pytest.raises(KeyError):
        assistant.ask(999, "Question ?")


def test_deleting_a_conversation_deletes_its_messages(assistant: Assistant) -> None:
    conversation = assistant.create()
    assistant.ask(conversation, "Moment d'une force ?")
    assistant.delete(conversation)
    assert assistant.conversations() == [] and assistant.messages(conversation) == []


def test_relevance_threshold_per_model() -> None:
    from dataclasses import replace

    from aerostudy.rag.assistant import min_similarity, relevant
    from aerostudy.rag.index import SearchHit

    hit = SearchHit(1, "T", "t.pdf", "pdf", "page", "1", None, 1, "x", "x", 1.0, None, 1, 0.40)
    assert min_similarity("bge-m3:latest") == 0.45 and min_similarity("autre") is None
    assert not relevant(hit, 0.45)  # far in meaning, no keyword
    assert relevant(replace(hit, similarity=0.5), 0.45)
    assert relevant(replace(hit, lexical_rank=3), 0.45)  # keywords always count
    assert relevant(hit, None)  # model not measured: the model decides


def test_weak_semantic_matches_need_distinct_terms_in_one_passage() -> None:
    from dataclasses import replace

    from aerostudy.rag.assistant import supported
    from aerostudy.rag.index import SearchHit

    hit = SearchHit(1, "T", "t.pdf", "pdf", "page", "1", None, 1, "Mécaniques", "", 1, 1, 1, 0.495)
    query = "Date de l'examen de mécanique ?"
    assert not supported(query, [hit], "bge-m3:latest")
    assert not supported(query, [hit, replace(hit, text="date")], "bge-m3")
    assert supported("mecanique", [hit], "bge-m3")
    assert supported(query, [replace(hit, text="examen mécanique")], "bge-m3")
    assert not supported("mécanique", [replace(hit, similarity=0.42)], "bge-m3")
    assert supported(query, [replace(hit, similarity=None)], "bge-m3")
    assert supported(query, [hit], "other")
    semantic = replace(hit, lexical_rank=None)
    assert not supported(query, [semantic], "bge-m3")
    assert supported(query, [replace(semantic, similarity=0.50)], "bge-m3")


def test_profile_not_exposed_to_generic_provider(
    assistant: Assistant, provider: FakeProvider
) -> None:
    conversation = assistant.create()
    assistant.ask(conversation, "Comment calculer le moment d'une force ?", local_profile="PRIVATE")
    assert provider.calls and "PRIVATE" not in repr(provider.calls)
    assert "PRIVATE" not in repr(assistant.messages(conversation))
