"""Exercise packaging metadata without depending on a local PyInstaller installation."""

import json
import sys
from importlib.metadata import PathDistribution
from pathlib import Path

import pytest

from installer import package_notices


@pytest.fixture
def package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    site = tmp_path / "site-packages"
    dist = site / "example-1.dist-info"
    notices = dist / "licenses" / "third-party"
    notices.mkdir(parents=True)
    (dist / "METADATA").write_text("Name: example\nVersion: 1\n", encoding="utf-8")
    (dist / "RECORD").write_text(
        "example.py,,\nexample-1.dist-info/licenses/third-party/MIT.txt,,\n"
        "example/LICENSE,,\n../LICENSE,,\nexample/licenses/__init__.py,,\n",
        encoding="utf-8",
    )
    (notices / "MIT.txt").write_bytes(b"nested notice")
    (site / "example.py").touch()
    (site / "example").mkdir()
    (site / "example/licenses").mkdir()
    (site / "example/licenses/__init__.py").touch()
    (tmp_path / "LICENSE").touch()
    (site / "example" / "LICENSE").write_bytes(b"library")
    (tmp_path / "LICENSE.txt").write_bytes(b"runtime")
    (tmp_path / "AeroStudy.exe").touch()
    tables = {
        "PYZ": ("archive", [("example", str(site / "example.py"), "PYMODULE")]),
        "COLLECT": ([("demo.dll", str(tmp_path / "demo.dll"), "BINARY")],),
    }
    for key, value in tables.items():
        (tmp_path / f"{key}-00.toc").write_text(repr(value), encoding="utf-8")
    monkeypatch.setattr(package_notices, "distributions", lambda: [PathDistribution(dist)])
    monkeypatch.setattr(sys, "base_prefix", str(tmp_path))
    return tmp_path


def test_notices_are_relative_and_reproducible(package: Path) -> None:
    package_notices.write_notices(package, package, verify=False)
    package_notices.write_notices(package, package, verify=True)
    root = package / "NOTICES"
    manifest = (root / "inventory.json").read_text(encoding="utf-8")
    assert str(package.name) not in manifest
    data = json.loads(manifest)
    assert data["distributions"] == {"example": "1"}
    assert data["native_outside_wheels"] == ["demo.dll"]
    assert (root / "wheels/example/example-1.dist-info/licenses/third-party/MIT.txt").read_bytes()
    assert (root / "wheels/example/example/LICENSE").read_bytes() == b"library"
    assert not (root / "wheels/LICENSE").exists()
    assert not list(root.rglob("*.py"))
    with pytest.raises(FileExistsError):
        package_notices.write_notices(package, package, verify=False)


@pytest.mark.parametrize("damage", ["extra", "modified", "missing"])
def test_verify_rejects_an_incomplete_or_modified_set(package: Path, damage: str) -> None:
    package_notices.write_notices(package, package, verify=False)
    root = package / "NOTICES"
    if damage == "extra":
        (root / "unexpected.txt").touch()
    elif damage == "modified":
        (root / "Python/LICENSE.txt").write_bytes(b"changed")
    else:
        (root / "inventory.json").unlink()
    with pytest.raises((ValueError, FileNotFoundError)):
        package_notices.write_notices(package, package, verify=True)


def test_wrong_environment_does_not_create_notices(
    package: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(package_notices, "distributions", lambda: list[PathDistribution]())
    with pytest.raises(ValueError, match="Unmatched"):
        package_notices.write_notices(package, package, verify=False)
    assert not (package / "NOTICES").exists()
