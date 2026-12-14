"""Safety checks before import: real type, size, Office archives, macros."""

import zipfile
from pathlib import Path

import pytest

from aerostudy.core.errors import DocumentRejectedError
from aerostudy.documents.checks import FileKind, Limits, check_file
from tests.documents.conftest import CORPUS, EDGE


def rejection(path: Path, limits: Limits | None = None) -> str:
    with pytest.raises(DocumentRejectedError) as info:
        check_file(path, limits)
    assert info.value.params["name"] == path.name
    return info.value.message_key


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("cm_mecanique_solide.pdf", FileKind.PDF),
        ("scan_electronique.pdf", FileKind.PDF),
        ("cours_aero_atmosphere_portance.docx", FileKind.DOCX),
        ("diaporama_rdm_traction.pptx", FileKind.PPTX),
        ("donnees_isa_materiaux.xlsx", FileKind.XLSX),
        ("notes_vecteurs.md", FileKind.MARKDOWN),
        ("fiche_thermo.txt", FileKind.TEXT),
        ("scan_electronique.png", FileKind.PNG),
    ],
)
def test_corpus_files_are_accepted(name: str, kind: FileKind) -> None:
    assert check_file(CORPUS / name) is kind


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("vide.txt", "import.rejected.empty"),
        ("vide.pdf", "import.rejected.empty"),
        ("image_deguisee_en_pdf.pdf", "import.rejected.type_mismatch"),
        ("texte_deguise_en_docx.docx", "import.rejected.type_mismatch"),
    ],
)
def test_edge_cases_are_rejected(name: str, key: str) -> None:
    assert rejection(EDGE / name) == key


def test_truncated_pdf_passes_the_signature_check() -> None:
    # Its header is right: the reader refuses it later (see test_extract).
    assert check_file(EDGE / "pdf_tronque.pdf") is FileKind.PDF


def test_extension_decides_nothing_alone(tmp_path: Path) -> None:
    fake = tmp_path / "cours.png"
    fake.write_bytes((CORPUS / "cm_mecanique_solide.pdf").read_bytes())
    assert rejection(fake) == "import.rejected.type_mismatch"
    binary = tmp_path / "notes.txt"
    binary.write_bytes(b"abc\x00def")
    assert rejection(binary) == "import.rejected.type_mismatch"
    pdf_as_text = tmp_path / "notes.md"
    pdf_as_text.write_bytes(b"%PDF-1.7\n...")
    assert rejection(pdf_as_text) == "import.rejected.type_mismatch"


@pytest.mark.parametrize("suffix", [".docm", ".xlsm", ".pptm"])
def test_macro_extensions_are_refused(tmp_path: Path, suffix: str) -> None:
    path = tmp_path / f"macro{suffix}"
    path.write_bytes(b"PK\x03\x04")
    assert rejection(path) == "import.rejected.macros"


def office_zip(path: Path, main_part: str, extra: dict[str, bytes] | None = None) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", b"<Types/>")
        archive.writestr(main_part, b"<document/>")
        for name, data in (extra or {}).items():
            archive.writestr(name, data)
    return path


def test_hidden_vba_project_is_refused(tmp_path: Path) -> None:
    path = office_zip(tmp_path / "cours.docx", "word/document.xml", {"word/vbaProject.bin": b"x"})
    assert rejection(path) == "import.rejected.macros"


def test_macro_content_type_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "cours.xlsx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            b'<Types><Override ContentType="application/vnd.ms-excel.sheet.macroEnabled.main+xml"/>'
            b"</Types>",
        )
        archive.writestr("xl/workbook.xml", b"<workbook/>")
    assert rejection(path) == "import.rejected.macros"


def test_zip_that_is_not_the_announced_office_file(tmp_path: Path) -> None:
    path = office_zip(tmp_path / "cours.pptx", "word/document.xml")
    assert rejection(path) == "import.rejected.type_mismatch"


def test_office_archive_bounds(tmp_path: Path) -> None:
    bomb = office_zip(tmp_path / "bombe.docx", "word/document.xml", {"big.xml": b"0" * 200_000})
    assert bomb.stat().st_size < 5_000  # compresses very well
    small = Limits(max_unzipped_bytes=100_000)
    assert rejection(bomb, small) == "import.rejected.archive_too_large"
    many = Limits(max_zip_entries=2)
    assert rejection(bomb, many) == "import.rejected.archive_too_large"
    assert check_file(bomb) is FileKind.DOCX  # within the default bounds


def test_broken_zip_is_unreadable(tmp_path: Path) -> None:
    path = tmp_path / "cours.xlsx"
    path.write_bytes(b"PK\x03\x04" + b"\x00" * 50)
    assert rejection(path) == "import.rejected.unreadable"


def test_old_and_encrypted_office_files(tmp_path: Path) -> None:
    ole = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 100
    old = tmp_path / "cours.doc"
    old.write_bytes(ole)
    assert rejection(old) == "import.rejected.legacy_office"
    protected = tmp_path / "cours.docx"  # Office stores password-protected files this way
    protected.write_bytes(ole)
    assert rejection(protected) == "import.rejected.encrypted"


def test_unsupported_and_too_large(tmp_path: Path) -> None:
    other = tmp_path / "archive.zip"
    other.write_bytes(b"PK\x03\x04")
    assert rejection(other) == "import.rejected.unsupported"
    big = CORPUS / "scan_electronique.pdf"
    with pytest.raises(DocumentRejectedError) as info:
        check_file(big, Limits(max_file_bytes=1024))
    assert info.value.message_key == "import.rejected.too_large"
    assert info.value.params["max_mb"] == 0


def test_missing_file_is_unreadable(tmp_path: Path) -> None:
    assert rejection(tmp_path / "absent.pdf") == "import.rejected.unreadable"
