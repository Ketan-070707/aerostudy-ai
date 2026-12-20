"""Automatic classification: a proposal from the file name, the folders and the first page."""

from pathlib import Path

import pytest

from aerostudy.documents.classify import DocType, propose


@pytest.mark.parametrize(
    ("path", "subject", "doc_type"),
    [
        (Path("C:/Cours/Mécanique/TD3_statique.pdf"), "Mécanique", DocType.TUTORIAL),
        (Path("C:/IPSA/Aero 2/Aérodynamique/CM2 portance.pdf"), "Aérodynamique", DocType.LECTURE),
        (
            Path("C:/Annales/RDM/partiel_2024_corrige.pdf"),
            "Résistance des matériaux",
            DocType.SOLUTION,
        ),
        (Path("C:/S3/Electronique/TP1 - diodes.docx"), "Électronique", DocType.LAB),
        (Path("C:/Cours/Maths/annale_janvier.pdf"), "Mathématiques", DocType.EXAM),
        (Path("C:/Downloads/Gestion de projet/planning.xlsx"), "Gestion de projet", None),
    ],
)
def test_proposal_from_name_and_folders(path: Path, subject: str, doc_type: DocType | None) -> None:
    proposal = propose(path, [])
    assert (proposal.subject, proposal.doc_type) == (subject, doc_type)


def test_generic_folders_and_drives_are_not_subjects() -> None:
    assert propose(Path("C:/Downloads/scan001.png"), []).subject is None
    assert propose(Path("D:/notes.txt"), []).subject is None


def test_first_page_helps_when_the_name_says_nothing() -> None:
    proposal = propose(
        Path("C:/Downloads/doc12.pdf"), [], "Thermodynamique\nCours 1 : premier principe"
    )
    assert proposal.subject == "Thermodynamique" and proposal.doc_type is DocType.LECTURE


def test_first_chapter_found_is_proposed() -> None:
    proposal = propose(Path("C:/x/cours.pdf"), [None, "1. Statique", "2. Dynamique"])
    assert proposal.chapter == "1. Statique"


def test_nothing_found_gives_an_empty_proposal() -> None:
    proposal = propose(Path("C:/Users/doc.pdf"), [], "lorem ipsum")
    assert proposal.doc_type is None and proposal.chapter is None


def test_account_folders_are_never_a_subject() -> None:
    home = Path("C:/Users/etudiant")
    assert propose(home / "Downloads" / "doc.pdf", [], home=home).subject is None
    assert propose(Path("C:/Users/etudiant/doc.pdf"), [], home=home).subject is None
    assert propose(Path("C:/Users/autre/doc.pdf"), [], home=home).subject == "autre"
    nested = home / "OneDrive" / "Mécanique des fluides" / "TD1.pdf"
    assert propose(nested, [], home=home).subject == "Mécanique"  # keyword wins
