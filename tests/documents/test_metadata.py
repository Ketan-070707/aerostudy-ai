"""Document metadata: proposal at import, editing, favourites, versions, opening copy."""

import os
import shutil
import stat
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from aerostudy.documents.library import Library, Metadata
from tests.documents.conftest import CORPUS


def _metadata(library: Library, document_id: int) -> Metadata:
    d = library.document(document_id)
    assert d is not None
    return Metadata(d.title, d.subject, d.doc_type, d.chapter, d.doc_date, d.favorite)


def test_import_stores_an_unconfirmed_proposal(library: Library, tmp_path: Path) -> None:
    folder = tmp_path / "Mécanique"
    folder.mkdir()
    shutil.copy(CORPUS / "td_statique_corrige.pdf", folder / "td_statique_corrige.pdf")
    document_id = library.import_one(folder / "td_statique_corrige.pdf").document_id
    assert document_id is not None
    document = library.document(document_id)
    assert document is not None
    assert (document.subject, document.doc_type) == ("Mécanique", "solution")
    assert document.chapter  # from the extracted headings
    assert not document.metadata_confirmed and not document.favorite


def test_editing_confirms_and_trims(library: Library) -> None:
    document_id = library.import_one(CORPUS / "notes_vecteurs.md").document_id or 0
    library.update_metadata(
        document_id,
        Metadata("  Vecteurs  ", "  Maths ", "lecture", "", date(2026, 9, 15), True),
    )
    document = library.document(document_id)
    assert document is not None
    assert (document.title, document.subject, document.doc_type) == ("Vecteurs", "Maths", "lecture")
    assert document.chapter is None and document.doc_date == date(2026, 9, 15)
    assert document.favorite and document.metadata_confirmed


def test_empty_title_and_unknown_document_are_refused(library: Library) -> None:
    document_id = library.import_one(CORPUS / "fiche_thermo.txt").document_id or 0
    with pytest.raises(ValueError, match="title"):
        library.update_metadata(document_id, replace(_metadata(library, document_id), title=" "))
    with pytest.raises(KeyError):
        library.update_metadata(999, _metadata(library, document_id))


def test_favorite_and_recent(library: Library) -> None:
    first = library.import_one(CORPUS / "fiche_thermo.txt").document_id or 0
    second = library.import_one(CORPUS / "notes_vecteurs.md").document_id or 0
    library.set_favorite(first, True)
    assert [d.id for d in library.documents() if d.favorite] == [first]
    assert [d.id for d in library.recent(5)] == [second, first]
    assert [d.id for d in library.recent(1)] == [second]


def test_new_version_keeps_confirmed_metadata(library: Library, tmp_path: Path) -> None:
    source = tmp_path / "cours.md"
    source.write_text("# Statique\n\nv1", encoding="utf-8")
    first = library.import_one(source).document_id or 0
    library.update_metadata(
        first, Metadata("Statique", "Mécanique", "lecture", "Statique", None, True)
    )
    source.write_text("# Statique\n\nv2", encoding="utf-8")
    second = library.import_one(source).document_id or 0
    document = library.document(second)
    assert document is not None and document.version == 2
    assert (document.title, document.subject, document.favorite) == ("Statique", "Mécanique", True)
    assert document.metadata_confirmed
    assert [v.version for v in library.versions(second)] == [2, 1]
    assert [v.version for v in library.versions(first)] == [2, 1]
    assert library.versions(999) == []


def test_copy_for_opening_is_read_only_and_never_the_original(library: Library) -> None:
    document_id = library.import_one(CORPUS / "cours_aero_atmosphere_portance.docx").document_id
    assert document_id is not None
    library.update_metadata(
        document_id, replace(_metadata(library, document_id), title='Cours: "aéro" / ISA?')
    )
    copy = library.copy_for_opening(document_id)
    stored = library.stored_path(document_id)
    assert copy != stored and copy.read_bytes() == stored.read_bytes()
    assert copy.suffix == ".docx" and not set('<>:"/|?*' + chr(92)) & set(copy.name)
    assert not os.access(copy, os.W_OK)
    again = library.copy_for_opening(document_id)  # replaces the read-only copy
    assert again == copy and not (copy.stat().st_mode & stat.S_IWRITE)
    library.delete(document_id)
    assert not stored.exists() and not copy.exists() and not copy.parent.exists()
