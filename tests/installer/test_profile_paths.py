"""Verify the release check without depending on the Windows build toolchain."""

from collections.abc import Iterator
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from installer import check_profile_paths

PROFILE = Path("C:/Users/Example Student")


@pytest.mark.parametrize(
    "location, text, encoding",
    [
        ("raw", "c:/USERS/Example Student", "utf-8"),
        ("raw", r"C:\Users\Example Student", "utf-16-le"),
        ("zip", r"C:\\Users\\Example Student", "utf-8"),
        ("archive", r"C:\Users\Example Student", "utf-8"),
    ],
)
def test_check_rejects_embedded_profile_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, location: str, text: str, encoding: str
) -> None:
    data = text.encode(encoding)
    # Split the path across two consecutive reads.
    (tmp_path / "module.dll").write_bytes(
        b"x" * (1024 * 1024 - 9) + (data if location == "raw" else b"")
    )
    with ZipFile(tmp_path / "library.zip", "w", ZIP_DEFLATED) as archive:
        archive.writestr("source.pyc", data if location == "zip" else b"ok")
    embedded = data if location == "archive" else b"ok"

    def embedded_modules(_: Path) -> Iterator[bytes]:
        yield embedded

    monkeypatch.setattr(check_profile_paths, "_embedded", embedded_modules)
    with pytest.raises(ValueError, match="Local profile path") as caught:
        check_profile_paths.verify(tmp_path, PROFILE)
    assert "Example Student" not in str(caught.value)


def test_other_paths_are_not_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "sample.txt").write_bytes(b"C:/Users/Public")

    def embedded_modules(_: Path) -> Iterator[bytes]:
        yield b"relative/module.py"

    monkeypatch.setattr(check_profile_paths, "_embedded", embedded_modules)
    check_profile_paths.verify(tmp_path, PROFILE)
