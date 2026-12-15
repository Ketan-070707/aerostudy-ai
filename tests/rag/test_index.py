"""Search index: passages, keywords, meaning, fusion, versions, deletion."""

from pathlib import Path

import pytest
from sqlalchemy import select, text, update

from aerostudy.ai.embeddings import EmbeddingError
from aerostudy.core.errors import TaskCancelledError
from aerostudy.core.tasks import TaskManager, TaskState
from aerostudy.database.models import DocumentUnit, SearchChunk, SearchVector
from aerostudy.documents.library import Library
from aerostudy.rag.index import (
    SearchIndex,
    fold,
    fts_query,
    query_instruction,
    query_terms,
    rrf,
    snippet,
)
from tests.rag.conftest import CORPUS, FakeEmbedder


def imported(library: Library, *names: str) -> list[int]:
    ids: list[int] = []
    for name in names:
        result = library.import_one(CORPUS / name)
        assert result.document_id is not None
        ids.append(result.document_id)
    return ids


# ---------------------------------------------------------------- pure functions


def test_query_terms_drop_stop_words_and_repeats() -> None:
    assert query_terms("Comment calculer le moment d'une force ? Le moment !") == [
        "calculer",
        "moment",
        "force",
    ]
    assert query_terms("   ?! ") == []


def test_fts_query_uses_prefixes_for_long_words_only() -> None:
    assert fts_query(["moment", "cp"]) == '"moment"* OR "cp"'


def test_fold_keeps_one_character_per_character() -> None:
    assert fold("Mécanique À") == "mecanique a"
    assert len(fold("œuvre ﬁn")) == len("œuvre ﬁn")


def test_snippet_centres_on_the_first_term() -> None:
    text = "Introduction. " * 30 + "Le bras de levier est la distance. " + "Suite. " * 30
    piece = snippet(text, ["levier"], width=80)
    assert "levier" in piece and piece.startswith("…") and piece.endswith("…")
    assert len(piece) <= 82
    assert snippet("Court.", ["x"]) == "Court."
    assert snippet("é" * 300, ["absent"], width=50).startswith("é")


def test_rrf_rewards_agreement() -> None:
    fused = rrf([[1, 2, 3], [3, 4]])
    assert [item for item, _ in fused][:2] == [3, 1]


def test_query_instruction_by_model_family() -> None:
    assert query_instruction("qwen3-embedding:0.6b").startswith("Instruct:")
    assert query_instruction("bge-m3:latest") == ""


# ---------------------------------------------------------------- passages and keywords


def test_sync_cuts_passages_once(library: Library, index: SearchIndex) -> None:
    imported(library, "cm_mecanique_solide.pdf", "cours_aero_atmosphere_portance.docx")
    assert index.stats().documents_waiting == 2
    assert index.sync() == 2
    stats = index.stats()
    assert stats.passages > 5 and stats.documents_waiting == 0
    assert index.sync() == 0  # nothing changed


def test_keyword_search_ignores_accents_and_knows_the_page(
    library: Library, index: SearchIndex
) -> None:
    imported(library, "cm_mecanique_solide.pdf", "cours_aero_atmosphere_portance.docx")
    index.sync()
    results = index.search("bras de levier")
    assert results.hits and not results.semantic_used and results.semantic_error is None
    best = results.hits[0]
    assert (best.original_name, best.unit_kind, best.unit_ref) == (
        "cm_mecanique_solide.pdf",
        "page",
        "3",
    )
    assert "levier" in best.snippet.lower() and best.lexical_rank == 1
    assert index.search("MECANIQUE").hits  # « mécanique » without accent nor case
    assert index.search("xyzzy introuvable").hits == []
    assert index.search("le la les").hits == []  # only stop words


def test_section_titles_are_searched(library: Library, index: SearchIndex) -> None:
    # « Tropopause » is only in the title of section 1.1, not in its text.
    imported(library, "cours_aero_atmosphere_portance.docx")
    index.sync()
    hits = index.search("tropopause").hits
    assert hits and (hits[0].unit_kind, hits[0].unit_ref) == (
        "section",
        "1.1 Tropopause et stratosphère",
    )


def test_one_hit_per_unit(library: Library, index: SearchIndex) -> None:
    imported(library, "cm_mecanique_solide.pdf")
    index.sync()
    hits = index.search("moment force", limit=20).hits
    units = [(h.document_id, h.unit_ref) for h in hits]
    assert len(units) == len(set(units))


def test_changed_units_are_cut_again(library: Library, index: SearchIndex) -> None:
    (document_id,) = imported(library, "notes_vecteurs.md")
    index.sync()
    assert not index.search("aérodynamique stratosphérique").hits
    with index.db.session() as session:
        session.execute(
            update(DocumentUnit)
            .where(DocumentUnit.document_id == document_id)
            .values(text="Texte corrigé : aérodynamique stratosphérique.")
        )
    assert index.sync() == 1
    assert index.search("stratospherique").hits


def test_deleting_a_document_empties_its_passages_and_fts(
    library: Library, index: SearchIndex, embedder: FakeEmbedder
) -> None:
    (document_id,) = imported(library, "cm_mecanique_solide.pdf")
    index.sync()
    index.embed_pending(embedder)
    library.delete(document_id)
    assert index.search("moment").hits == []
    with index.db.session() as session:
        assert session.scalar(select(SearchChunk.id).limit(1)) is None
        assert session.scalar(select(SearchVector.chunk_id).limit(1)) is None
        fts = session.execute(
            text("SELECT count(*) FROM search_fts WHERE search_fts MATCH 'moment'")
        )
        assert fts.scalar() == 0
    assert index.stats().documents_waiting == 0


def test_superseded_versions_are_left_out(
    library: Library, index: SearchIndex, tmp_path: Path
) -> None:
    first = tmp_path / "v1" / "fiche.md"
    second = tmp_path / "v2" / "fiche.md"
    for path, body in ((first, "Ancienne version : gyroscope."), (second, "Nouvelle : gyroscope.")):
        path.parent.mkdir()
        path.write_text(f"# Fiche\n\n{body}", encoding="utf-8")
    old = library.import_one(first).document_id
    new = library.import_one(second).document_id
    assert old and new and new != old
    index.sync()
    hits = index.search("gyroscope").hits
    assert [h.document_id for h in hits] == [new]


# ---------------------------------------------------------------- meaning


def test_embeddings_are_computed_once_with_progress(
    library: Library, index: SearchIndex, embedder: FakeEmbedder
) -> None:
    imported(library, "cm_mecanique_solide.pdf", "td_statique_corrige.pdf")
    index.sync()
    total = index.pending_vectors(embedder.model)
    seen: list[tuple[int, int]] = []
    assert (
        index.embed_pending(embedder, progress=lambda d, t: seen.append((d, t)), batch=4) == total
    )
    assert seen[0] == (0, total) and seen[-1] == (total, total)
    assert index.pending_vectors(embedder.model) == 0
    assert index.stats(embedder.model).vectors == total
    calls = len(embedder.calls)
    assert index.embed_pending(embedder) == 0 and len(embedder.calls) == calls
    assert all(
        t.startswith(("cm_mecanique_solide", "td_statique_corrige")) for t in embedder.calls[0]
    )


def test_search_merges_keywords_and_meaning(
    library: Library, index: SearchIndex, embedder: FakeEmbedder
) -> None:
    imported(library, "cm_mecanique_solide.pdf", "cours_aero_atmosphere_portance.docx")
    index.sync()
    index.embed_pending(embedder)
    results = index.search("bras de levier", embedder=embedder)
    assert results.semantic_used and results.hits
    assert results.hits[0].unit_ref == "3"
    assert any(h.semantic_rank is not None for h in results.hits)
    assert embedder.calls[-1] == ["bras de levier"]  # unknown model: no instruction


def test_meaning_search_failure_falls_back_to_keywords(
    library: Library, index: SearchIndex
) -> None:
    imported(library, "cm_mecanique_solide.pdf")
    index.sync()
    broken = FakeEmbedder(fail_after=0)
    results = index.search("moment", embedder=broken)
    assert results.hits and not results.semantic_used
    assert results.semantic_error == "search.semantic.unavailable"


def test_failed_or_cancelled_run_keeps_finished_batches(
    library: Library, index: SearchIndex
) -> None:
    imported(library, "cm_mecanique_solide.pdf", "td_statique_corrige.pdf")
    index.sync()
    total = index.pending_vectors("fake-embed:1")
    with pytest.raises(EmbeddingError):
        index.embed_pending(FakeEmbedder(fail_after=1), batch=2)
    assert index.pending_vectors("fake-embed:1") == total - 2
    with pytest.raises(TaskCancelledError):
        index.embed_pending(FakeEmbedder(), cancelled=lambda: True)
    assert index.embed_pending(FakeEmbedder()) == total - 2


def test_changing_model_drops_the_old_vectors(
    library: Library, index: SearchIndex, embedder: FakeEmbedder
) -> None:
    imported(library, "notes_vecteurs.md")
    index.sync()
    count = index.embed_pending(embedder)
    other = FakeEmbedder(model="autre-modele")
    assert index.embed_pending(other) == count
    assert index.stats(embedder.model).vectors == 0
    assert index.stats(other.model).vectors == count
    # A query vector of another size is refused, not compared.
    with pytest.raises(EmbeddingError):
        index.semantic([1.0, 0.0], other.model)


def test_indexing_task(library: Library, index: SearchIndex, embedder: FakeEmbedder) -> None:
    imported(library, "notes_vecteurs.md", "cm_mecanique_solide.pdf")
    tasks = TaskManager()
    try:
        handle = index.start_indexing(tasks, "Indexation", embedder)
        outcome = handle.result(timeout=60)
        assert outcome.documents_cut == 2 and outcome.passages_embedded > 0
        assert outcome.semantic_error is None
        assert handle.state is TaskState.SUCCEEDED
        assert handle.progress[0] == 1.0
        again = index.start_indexing(tasks, "Indexation", None).result(timeout=60)
        assert (again.documents_cut, again.passages_embedded) == (0, 0)
        # Ollama stopped: the task succeeds (keywords are ready) and says why.
        library.import_one(CORPUS / "fiche_thermo.txt")
        down = index.start_indexing(tasks, "Indexation", FakeEmbedder("autre", fail_after=0))
        result = down.result(timeout=60)
        assert down.state is TaskState.SUCCEEDED
        assert result.documents_cut == 1
        assert result.semantic_error == "search.semantic.unavailable"
    finally:
        tasks.shutdown()
