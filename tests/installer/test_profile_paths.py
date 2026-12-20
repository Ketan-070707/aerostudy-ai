"""Verify the release check without depending on the Windows build toolchain."""

import hashlib
import json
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

    def embedded_modules(_: Path) -> Iterator[tuple[str, bytes]]:
        yield "numpy.__config__", embedded

    monkeypatch.setattr(check_profile_paths, "_embedded", embedded_modules)
    with pytest.raises(ValueError, match="Local profile path") as caught:
        check_profile_paths.verify(tmp_path, PROFILE)
    assert "Example Student" not in str(caught.value)


def test_other_paths_are_not_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "sample.txt").write_bytes(b"C:/Users/Public")

    def embedded_modules(_: Path) -> Iterator[tuple[str, bytes]]:
        yield "module", b"relative/module.py"

    monkeypatch.setattr(check_profile_paths, "_embedded", embedded_modules)
    check_profile_paths.verify(tmp_path, PROFILE)


def test_runner_requires_exact_wheel_member(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def empty(_: Path) -> Iterator[tuple[str, bytes]]:
        return iter(())

    monkeypatch.setattr(check_profile_paths, "_embedded", empty)
    runner = Path("C:/Users/runneradmin")
    package = tmp_path / "dist"
    member = package / "_internal" / "example.pyd"
    member.parent.mkdir(parents=True)
    data = b"C:/Users/runneradmin/build C:/Users/Example Student/local"
    member.write_bytes(data)
    monkeypatch.setattr(check_profile_paths, "__file__", str(tmp_path / "scanner.py"))
    (tmp_path / "runner_wheel_files.json").write_text(
        json.dumps({member.name: hashlib.sha256(data).hexdigest()}), encoding="utf-8"
    )
    check_profile_paths.verify(package, runner)
    with pytest.raises(ValueError, match="Local profile"):
        check_profile_paths.verify(package, PROFILE)
    member.write_bytes(data + b"changed")
    with pytest.raises(ValueError, match="Local profile"):
        check_profile_paths.verify(package, runner)
    member.write_bytes(data)
    member.rename(package / member.name)
    with pytest.raises(ValueError, match="Local profile"):
        check_profile_paths.verify(package, runner)


def test_runner_rejects_modified_embedded_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = b"C:/Users/runneradmin/build"
    monkeypatch.setattr(check_profile_paths, "__file__", str(tmp_path / "scanner.py"))
    (tmp_path / "runner_wheel_files.json").write_text(
        json.dumps({"PYZ:numpy.__config__": hashlib.sha256(data).hexdigest()}), encoding="utf-8"
    )

    def config(_: Path) -> Iterator[tuple[str, bytes]]:
        yield "numpy.__config__", data

    monkeypatch.setattr(check_profile_paths, "_embedded", config)
    check_profile_paths.verify(tmp_path, Path("C:/Users/runneradmin"))
    data += b"modified"
    with pytest.raises(ValueError, match="Local profile"):
        check_profile_paths.verify(tmp_path, Path("C:/Users/runneradmin"))
