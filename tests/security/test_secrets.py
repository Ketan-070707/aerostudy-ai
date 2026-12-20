"""Secrets encrypted by Windows (DPAPI) for the current user."""

import sys
from pathlib import Path

import pytest

from aerostudy.security.secrets import SecretError, SecretStore

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="DPAPI is Windows only")


def test_secret_round_trip_is_never_in_clear(tmp_path: Path) -> None:
    store = SecretStore(tmp_path / "secrets")
    store.save("moodle_token", "clé-fictive-123")
    assert store.has("moodle_token")
    assert store.load("moodle_token") == "clé-fictive-123"
    raw = (tmp_path / "secrets" / "moodle_token.bin").read_bytes()
    assert "clé-fictive-123".encode() not in raw and b"fictive" not in raw


def test_missing_and_deleted_secret(tmp_path: Path) -> None:
    store = SecretStore(tmp_path)
    assert store.load("moodle_token") is None
    store.save("moodle_token", "abc")
    store.delete("moodle_token")
    assert store.load("moodle_token") is None and not store.has("moodle_token")
    store.delete("moodle_token")  # deleting twice is fine


def test_damaged_file_reads_as_no_secret(tmp_path: Path) -> None:
    store = SecretStore(tmp_path)
    (tmp_path / "moodle_token.bin").write_bytes(b"not dpapi data")
    assert store.load("moodle_token") is None


@pytest.mark.parametrize("name", ["../evil", "Moodle", "", "a b"])
def test_names_cannot_leave_the_folder(tmp_path: Path, name: str) -> None:
    with pytest.raises(ValueError):
        SecretStore(tmp_path).save(name, "x")


def test_empty_secret_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SecretError):
        SecretStore(tmp_path).save("moodle_token", "")
