"""Moodle import against a fake Moodle on 127.0.0.1 (never the real site, never a real key)."""

from __future__ import annotations

import dataclasses
from collections.abc import Iterator
from pathlib import Path

import pytest

from aerostudy.documents.library import ImportReport, Library, Outcome
from aerostudy.integrations.moodle import (
    Course,
    MoodleClient,
    MoodleError,
    MoodleState,
    clean_name,
    normalise_site,
    synchronise,
)
from tests.documents.conftest import CORPUS
from tests.integrations.fake_moodle import TOKEN, FakeMoodle, serve


@pytest.fixture
def moodle() -> Iterator[FakeMoodle]:
    with serve() as fake:
        yield fake


def client_for(fake: FakeMoodle, token: str = TOKEN) -> MoodleClient:
    return MoodleClient(fake.base, token, timeout=5)


# ---------------------------------------------------------------------- addresses and names


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("moodle.ecole.fr", "https://moodle.ecole.fr"),
        ("https://moodle.ecole.fr/", "https://moodle.ecole.fr"),
        ("https://ecole.fr/moodle", "https://ecole.fr/moodle"),
        ("http://127.0.0.1:8080", "http://127.0.0.1:8080"),
    ],
)
def test_site_is_normalised(typed: str, expected: str) -> None:
    assert normalise_site(typed) == expected


@pytest.mark.parametrize(
    ("typed", "key"),
    [
        ("http://moodle.ecole.fr", "moodle.error.https"),
        ("ftp://moodle.ecole.fr", "moodle.error.https"),
        ("https://user:pass@moodle.ecole.fr", "moodle.error.site"),
        ("https://moodle.ecole.fr/?x=1", "moodle.error.site"),
        ("", "moodle.error.site"),
    ],
)
def test_unsafe_sites_are_refused(typed: str, key: str) -> None:
    with pytest.raises(MoodleError) as caught:
        normalise_site(typed)
    assert caught.value.message_key == key


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Cours 1.pdf", "Cours 1.pdf"),
        ("../../evil.pdf", "evil.pdf"),
        ("..\\..\\evil.docx", "evil.docx"),
        ('a<b>:"|?*.pdf', "a_b______.pdf"),
        ("x" * 300 + ".pdf", "x" * 120 + ".pdf"),
        ("...", "fichier"),
    ],
)
def test_file_names_are_cleaned(name: str, expected: str) -> None:
    assert clean_name(name) == expected


def test_malformed_key_is_refused_before_any_request(moodle: FakeMoodle) -> None:
    with pytest.raises(MoodleError) as caught:
        MoodleClient(moodle.base, "not a key!")
    assert caught.value.message_key == "moodle.error.token"
    assert moodle.calls == []


# ---------------------------------------------------------------------- web service


def test_courses_are_listed_as_plain_text(moodle: FakeMoodle) -> None:
    courses = client_for(moodle).courses()
    assert courses == [Course(4, "Aéro & fluides"), Course(3, "Mécanique du solide")]
    assert moodle.calls == ["core_webservice_get_site_info", "core_enrol_get_users_courses"]


def test_wrong_key_is_explained(moodle: FakeMoodle) -> None:
    with pytest.raises(MoodleError) as caught:
        client_for(moodle, "0" * 32).courses()
    assert caught.value.message_key == "moodle.error.token"
    assert "0" * 32 not in str(caught.value)  # the key never appears in an error


def test_disabled_service_is_explained(moodle: FakeMoodle) -> None:
    moodle.error = "servicenotavailable"
    with pytest.raises(MoodleError) as caught:
        client_for(moodle).courses()
    assert caught.value.message_key == "moodle.error.service"


def test_unreachable_site_is_explained() -> None:
    client = MoodleClient("http://127.0.0.1:9", TOKEN, timeout=2)
    with pytest.raises(MoodleError) as caught:
        client.courses()
    assert caught.value.message_key == "moodle.error.network"


def test_only_importable_files_on_the_same_host(moodle: FakeMoodle) -> None:
    moodle.files = {"cours.pdf": b"%PDF-1.4", "virus.exe": b"MZ"}
    moodle.extra_items = [
        {"type": "file", "filename": "ailleurs.pdf", "fileurl": "https://evil.example/a.pdf"},
        {"type": "url", "filename": "lien", "fileurl": f"{moodle.base}/x"},
    ]
    files, skipped = client_for(moodle).files(Course(3, "Méca"))
    assert [f.name for f in files] == ["cours.pdf"]
    assert skipped == 2  # the .exe and the file on another host; the link is not a file
    assert files[0].section == "Chapitre 1 & 2"
    assert "token" not in files[0].url


def test_download_refuses_a_redirect_elsewhere(moodle: FakeMoodle, tmp_path: Path) -> None:
    moodle.files = {"cours.pdf": b"%PDF-1.4"}
    (tmp_path / "out").mkdir()
    client = client_for(moodle)
    (file,) = client.files(Course(3, "Méca"))[0]
    moved = dataclasses.replace(file, url=f"{moodle.base}/redirect/cours.pdf")
    with pytest.raises(MoodleError) as caught:
        client.download(moved, tmp_path / "out", 10_000)
    assert caught.value.message_key == "moodle.error.host"
    assert list((tmp_path / "out").iterdir()) == []


def test_download_stops_past_the_size_limit(moodle: FakeMoodle, tmp_path: Path) -> None:
    moodle.files = {"gros.pdf": b"%PDF" + b"0" * 5000}
    (tmp_path / "out").mkdir()
    client = client_for(moodle)
    (file,) = client.files(Course(3, "Méca"))[0]
    with pytest.raises(MoodleError) as caught:
        client.download(file, tmp_path / "out", 1000)
    assert caught.value.message_key == "moodle.error.too_large"
    assert list((tmp_path / "out").iterdir()) == []


# ---------------------------------------------------------------------- synchronisation


def run_sync(moodle: FakeMoodle, library: Library, data: Path, state: MoodleState) -> ImportReport:
    return synchronise(
        client_for(moodle),
        [Course(3, "Mécanique du solide")],
        library,
        state,
        data / "moodle.json",
        data / "moodle-download",
        50 * 1024 * 1024,
        ImportReport(),
    )


def test_sync_imports_then_brings_only_what_changed(
    moodle: FakeMoodle,
    library: Library,
    isolated_data_dir: Path,
) -> None:
    moodle.files = {
        "cm_mecanique_solide.pdf": (CORPUS / "cm_mecanique_solide.pdf").read_bytes(),
        "fiche_thermo.txt": (CORPUS / "fiche_thermo.txt").read_bytes(),
    }
    state = MoodleState(site=moodle.base, courses=[3])
    report = run_sync(moodle, library, isolated_data_dir, state)
    assert report.total == 2 and report.count(Outcome.IMPORTED) == 2
    assert {d.original_name for d in library.documents()} == set(moodle.files)
    assert not (isolated_data_dir / "moodle-download").exists()  # temporary copies gone

    saved = MoodleState.load(isolated_data_dir / "moodle.json")
    assert saved.courses == [3] and len(saved.files) == 2
    assert TOKEN not in (isolated_data_dir / "moodle.json").read_text(encoding="utf-8")

    moodle.downloads.clear()
    again = run_sync(moodle, library, isolated_data_dir, saved)
    assert again.total == 0 and moodle.downloads == []  # nothing new: nothing downloaded

    moodle.modified["fiche_thermo.txt"] = 2000
    moodle.files["fiche_thermo.txt"] += b"\nAjout du professeur.\n"
    changed = run_sync(moodle, library, isolated_data_dir, saved)
    assert moodle.downloads == ["fiche_thermo.txt"]
    assert changed.results[0].outcome is Outcome.NEW_VERSION


def test_failed_download_is_reported_and_tried_again(
    moodle: FakeMoodle,
    library: Library,
    isolated_data_dir: Path,
) -> None:
    moodle.files = {"fiche_thermo.txt": (CORPUS / "fiche_thermo.txt").read_bytes()}
    state = MoodleState(site=moodle.base, courses=[3])
    report = synchronise(
        client_for(moodle),
        [Course(3, "Méca")],
        library,
        state,
        isolated_data_dir / "moodle.json",
        isolated_data_dir / "moodle-download",
        10,  # every file is too large
        ImportReport(),
    )
    (result,) = report.results
    assert result.outcome is Outcome.FAILED and result.message_key == "moodle.error.too_large"
    assert state.files == set()


def test_unreadable_state_starts_again(tmp_path: Path) -> None:
    path = tmp_path / "moodle.json"
    path.write_text("{pas du json", encoding="utf-8")
    assert MoodleState.load(path) == MoodleState()


def test_malformed_file_address_is_skipped(moodle: FakeMoodle) -> None:
    moodle.extra_items = [
        {"type": "file", "filename": "a.pdf", "fileurl": f"{moodle.base}/x y.pdf"},
        {"type": "file", "filename": "b.pdf", "fileurl": f"{moodle.base}/b.pdf\r\nX: 1"},
    ]
    files, skipped = client_for(moodle).files(Course(3, "Méca"))
    assert files == [] and skipped == 2


def test_unexpected_download_error_never_quotes_the_key(
    moodle: FakeMoodle, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    moodle.files = {"cours.pdf": b"%PDF-1.4"}
    client = client_for(moodle)
    (file,) = client.files(Course(3, "Méca"))[0]

    def explode(request: object, timeout: float = 0) -> object:
        raise ValueError(f"bad request {getattr(request, 'full_url', '')}")

    monkeypatch.setattr(client._opener, "open", explode)  # pyright: ignore[reportPrivateUsage]
    (tmp_path / "out").mkdir()
    with pytest.raises(MoodleError) as caught:
        client.download(file, tmp_path / "out", 10_000)
    assert TOKEN not in str(caught.value) and caught.value.__cause__ is None
    assert caught.value.__suppress_context__
