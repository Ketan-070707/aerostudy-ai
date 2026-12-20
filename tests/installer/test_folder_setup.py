"""Exercise packaging from an isolated folder. Do not execute a real installed binary."""

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from installer.prepare_folder import prepare


@pytest.fixture
def package(tmp_path: Path) -> Path:
    folder = tmp_path / "AeroStudy"
    (folder / "NOTICES").mkdir(parents=True)
    (folder / "NOTICES/inventory.json").write_bytes(b"{}")
    (folder / "AeroStudy.exe").write_bytes(b"test")
    (folder / "_internal").mkdir()
    (folder / "_internal/cours été.txt").write_bytes(b"example")
    return folder


def test_manifest_covers_all_files_and_preserves_previous_setup(package: Path) -> None:
    root = package.parent
    prepare(package, root)
    info = (root / "AeroStudy-files.json").read_text(encoding="utf-8")
    assert str(root.name) not in info
    files = json.loads(info)
    assert files == {
        "AeroStudy.exe": hashlib.sha256(b"test").hexdigest(),
        "NOTICES/inventory.json": hashlib.sha256(b"{}").hexdigest(),
        "_internal/cours été.txt": hashlib.sha256(b"example").hexdigest(),
    }
    assert (root / "Install-AeroStudy.ps1").read_bytes().startswith(b"\xef\xbb\xbf")
    with pytest.raises(FileExistsError):
        prepare(package, root)


@pytest.mark.parametrize("filename", ["session.log", "previous.db", "cache.pyc"])
def test_profile_or_cache_blocks_setup(package: Path, filename: str) -> None:
    (package / filename).touch()
    with pytest.raises(ValueError, match="Unexpected package file"):
        prepare(package, package.parent)
    assert not (package.parent / "Install-AeroStudy.ps1").exists()


def test_no_nested_installation_or_incomplete_inventory(package: Path) -> None:
    with pytest.raises(ValueError, match="outside"):
        prepare(package, package / "subdir")
    (package / "NOTICES/inventory.json").unlink()
    with pytest.raises(ValueError, match="inventory"):
        prepare(package, package.parent)


@pytest.mark.skipif(
    os.name != "nt" or not shutil.which("pwsh"), reason="Requires PowerShell 7 on Windows"
)
@pytest.mark.parametrize("damage", ["extra", "modified", "missing"])
def test_corrupt_update_keeps_existing_shortcut(package: Path, damage: str) -> None:
    root = package.parent
    prepare(package, root)
    local = root / "local"
    app = local / "Programs/AeroStudy AI"
    app.mkdir(parents=True)
    link = app / "AeroStudy AI (Windows).lnk"
    link.write_bytes(b"original")
    text = package / "_internal/cours été.txt"
    if damage == "extra":
        (package / "unexpected.txt").touch()
    elif damage == "missing":
        text.unlink()
    else:
        text.write_bytes(b"changed")
    result = subprocess.run(
        ["pwsh", "-NoProfile", "-NonInteractive", "-File", "Install-AeroStudy.ps1", "-LocalOnly"],
        env=dict(os.environ, LOCALAPPDATA=str(local), APPDATA=str(root / "roaming")),
        cwd=root,
        capture_output=True,
        timeout=45,
    )
    assert result.returncode != 0
    assert b"Test-ReleaseTree" in result.stderr or any(
        msg in result.stderr for msg in (b"incomplet", b"Incomplete", b"inattendu", b"Unexpected")
    ), result.stderr
    assert link.read_bytes() == b"original"
    assert not (app / "checks").exists()
