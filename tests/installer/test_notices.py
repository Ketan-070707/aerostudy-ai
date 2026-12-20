"""Exercise packaging metadata without depending on a local PyInstaller installation."""

import hashlib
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
    notices = dist / "licenses" / "dep"
    notices.mkdir(parents=True)
    (dist / "METADATA").write_text("Name: example\nVersion: 1\n", encoding="utf-8")
    (dist / "RECORD").write_text(
        "example/demo.dll,,\nexample/CC0 legal code - maps.txt,,\n"
        "example.py,,\nexample-1.dist-info/licenses/dep/MIT.txt,,\n"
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
    (site / "example/CC0 legal code - maps.txt").write_bytes(b"CC0")
    (site / "example/demo.dll").write_bytes(b"wheel")
    (tmp_path / "demo.dll").write_bytes(b"other")
    (tmp_path / "AeroStudy.exe").write_bytes(b"app")
    target = tmp_path / "pkg"
    (target / "_internal/sub").mkdir(parents=True)
    (target / "AeroStudy.exe").write_bytes(b"app")
    (target / "_internal/demo.dll").write_bytes(b"other")
    (target / "_internal/sub/demo.dll").write_bytes(b"wheel")
    tables = {
        "PYZ": ("archive", [("example", str(site / "example.py"), "PYMODULE")]),
        "COLLECT": (
            [
                ("AeroStudy.exe", str(tmp_path / "AeroStudy.exe"), "EXECUTABLE"),
                ("demo.dll", str(tmp_path / "demo.dll"), "BINARY"),
                ("sub/demo.dll", str(site / "example/demo.dll"), "BINARY"),
            ],
        ),
    }
    for key, value in tables.items():
        (tmp_path / f"{key}-00.toc").write_text(repr(value), encoding="utf-8")
    monkeypatch.setattr(package_notices, "distributions", lambda: [PathDistribution(dist)])
    monkeypatch.setattr(sys, "base_prefix", str(tmp_path))
    return target


def test_notices_are_relative_and_reproducible(package: Path) -> None:
    package_notices.write_notices(package.parent, package, verify=False)
    package_notices.write_notices(package.parent, package, verify=True)
    root = package / "NOTICES"
    manifest = (root / "inventory.json").read_text(encoding="utf-8")
    assert package.parent.name not in manifest
    data = json.loads(manifest)
    assert data["distributions"] == {"example": "1"}
    assert data["sha256"]["Qt/LGPL-3.0.txt"] == (
        "e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118"
    )
    assert data["sha256"]["Qt/GPL-3.0.txt"] == (
        "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986"
    )
    assert (root / "Qt/README.txt").is_file()
    assert data["native_outside_wheels"] == ["AeroStudy.exe", "_internal/demo.dll"]
    assert data["native_origins"] == {
        "AeroStudy.exe": "PyInstaller",
        "_internal/demo.dll": "Python",
    }
    assert data["native_wheels"] == {"_internal/sub/demo.dll": "example"}
    assert data["native_sha256"] == {
        "AeroStudy.exe": hashlib.sha256(b"app").hexdigest(),
        "_internal/demo.dll": hashlib.sha256(b"other").hexdigest(),
        "_internal/sub/demo.dll": hashlib.sha256(b"wheel").hexdigest(),
    }
    assert (root / "wheels/example/example/CC0 legal code - maps.txt").read_bytes() == b"CC0"
    assert (root / "wheels/example/example-1.dist-info/licenses/dep/MIT.txt").read_bytes()
    assert (root / "wheels/example/example/LICENSE").read_bytes() == b"library"
    assert not (root / "wheels/LICENSE").exists()
    assert not list(root.rglob("*.py"))
    with pytest.raises(FileExistsError):
        package_notices.write_notices(package.parent, package, verify=False)


@pytest.mark.parametrize("damage", ["extra", "modified", "missing"])
def test_verify_rejects_an_incomplete_or_modified_set(package: Path, damage: str) -> None:
    package_notices.write_notices(package.parent, package, verify=False)
    root = package / "NOTICES"
    if damage == "extra":
        (root / "unexpected.txt").touch()
    elif damage == "modified":
        (root / "Python/LICENSE.txt").write_bytes(b"changed")
    else:
        (root / "inventory.json").unlink()
    with pytest.raises((ValueError, FileNotFoundError)):
        package_notices.write_notices(package.parent, package, verify=True)


def test_wrong_environment_does_not_create_notices(
    package: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(package_notices, "distributions", lambda: list[PathDistribution]())
    with pytest.raises(ValueError, match="Unmatched"):
        package_notices.write_notices(package.parent, package, verify=False)
    assert not (package / "NOTICES").exists()


@pytest.mark.parametrize("damage", ["extra", "modified", "missing", "both"])
def test_verify_rejects_native_drift(package: Path, damage: str) -> None:
    package_notices.write_notices(package.parent, package, verify=False)
    binary = package / "_internal/sub/demo.dll"
    if damage == "extra":
        (package / "other.PYD").touch()
    elif damage == "missing":
        binary.unlink()
    else:
        binary.write_bytes(b"other")
        if damage == "both":
            # A matching change to the input must still disagree with the original inventory.
            (package.parent / "site-packages/example/demo.dll").write_bytes(b"other")
    with pytest.raises(ValueError):
        package_notices.write_notices(package.parent, package, verify=True)


def test_build_rejects_mismatched_executable_before_writing_notices(package: Path) -> None:
    (package / "AeroStudy.exe").write_bytes(b"bad")
    with pytest.raises(ValueError, match="Changed native file"):
        package_notices.write_notices(package.parent, package, verify=False)
    assert not (package / "NOTICES").exists()


def test_native_dll_from_unrelated_path_is_rejected_even_with_matching_bytes(package: Path) -> None:
    base = package.parent
    host = base / "unrelated"
    host.mkdir()
    dll = host / "demo.dll"
    dll.write_bytes((package / "_internal/demo.dll").read_bytes())
    table = base / "COLLECT-00.toc"
    index = table.read_text(encoding="utf-8")
    table.write_text(index.replace(repr(str(base / "demo.dll")), repr(str(dll))), encoding="utf-8")
    with pytest.raises(ValueError, match="Unrecognized native build input"):
        package_notices.write_notices(base, package, verify=False)
    assert not (package / "NOTICES").exists()


@pytest.mark.parametrize(
    "name",
    [
        "Qt6VirtualKeyboard.dll",
        "QtVirtualKeyboardPlugin.dll",
        "Qt6Quick3DUtils.dll",
        "Qt6Charts.dll",
        "Qt6DataVisualization.dll",
        "qmldbg_quick3dprofiler.dll",
        "FFmpegMediaPlugin.DLL",
        "avcodec-63.dll",
        "swscale-11.dll",
    ],
)
def test_build_rejects_optional_components_before_writing_notices(package: Path, name: str) -> None:
    table = package.parent / "COLLECT-00.toc"
    index = table.read_text(encoding="utf-8")
    table.write_text(index.replace("sub/demo.dll", f"sub/{name}"), encoding="utf-8")
    with pytest.raises(ValueError, match="Excluded component"):
        package_notices.write_notices(package.parent, package, verify=False)
    assert not (package / "NOTICES").exists()
