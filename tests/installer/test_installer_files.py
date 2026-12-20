"""Static checks of the Windows installer files (the real installation is tested by hand,
see docs/collaboration/TEST_REPORT.md)."""

import importlib.util
import shutil
import struct
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BATS = (
    "Installer_AeroStudy.bat",
    "Demarrer_AeroStudy.bat",
    "Desinstaller_AeroStudy.bat",
    "Diagnostic_AeroStudy.bat",
)
SCRIPTS = ("installer/install.ps1", "installer/uninstall.ps1", "installer/install_folder.ps1")


@pytest.mark.parametrize("name", BATS)
def test_bat_files_are_ascii_and_crlf(name: str) -> None:
    data = (ROOT / name).read_bytes()
    data.decode("ascii")  # no accents in .bat code (cmd.exe code pages)
    assert b"\n" not in data.replace(b"\r\n", b"")


@pytest.mark.parametrize("name", SCRIPTS)
def test_powershell_scripts_have_a_bom(name: str) -> None:
    # Windows PowerShell 5.1 reads a file without BOM in the ANSI code page: accents break.
    assert (ROOT / name).read_bytes().startswith(b"\xef\xbb\xbf")


@pytest.mark.skipif(shutil.which("powershell") is None, reason="Windows PowerShell absent")
@pytest.mark.parametrize(
    "name", (*SCRIPTS, "installer/build_windows.ps1", "installer/check_windows.ps1")
)
def test_powershell_scripts_parse(name: str) -> None:
    command = (
        "$e = $null; [System.Management.Automation.Language.Parser]::ParseFile("
        f"'{ROOT / name}', [ref]$null, [ref]$e) | Out-Null; $e.Count"
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    assert result.stdout.strip() == "0"


def test_installer_never_uses_the_default_python() -> None:
    script = (ROOT / "installer/install.ps1").read_text(encoding="utf-8-sig")
    assert "py -3.13" in script
    assert "& python " not in script and "python.exe -m venv" not in script
    assert "--require-hashes" in script


def test_update_never_deletes_the_existing_environment() -> None:
    script = (ROOT / "installer/install.ps1").read_text(encoding="utf-8-sig")
    assert "Remove-Item" not in script
    assert "prochaine version" not in script and "next version" not in script


def test_requirements_are_pinned_with_hashes() -> None:
    text = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    pins = [line for line in text.splitlines() if "==" in line and not line.startswith("#")]
    assert any(line.startswith("pyside6-essentials==") for line in pins)
    assert text.count("--hash=sha256:") >= len(pins)


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv absent")
def test_requirements_match_the_lock() -> None:
    result = subprocess.run(
        ["uv", "export", "--locked", "--no-dev", "--no-emit-project", "--format",
         "requirements.txt", "--no-header", "-q"],
        cwd=ROOT, capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    committed = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    body = "\n".join(line for line in committed.splitlines() if not line.startswith("#"))
    assert body.strip() == result.stdout.strip(), "run the export command in requirements.txt"


def test_icon_contains_every_size() -> None:
    data = (ROOT / "assets/aerostudy.ico").read_bytes()
    reserved, kind, count = struct.unpack_from("<HHH", data)
    assert (reserved, kind) == (0, 1)
    sides = {struct.unpack_from("<B", data, 6 + 16 * i)[0] or 256 for i in range(count)}
    assert {16, 32, 48, 256} <= sides


def test_icon_script_builds_a_valid_ico(qapp: object) -> None:
    spec = importlib.util.spec_from_file_location("make_icon", ROOT / "scripts/make_icon.py")
    assert spec is not None and spec.loader is not None
    make_icon = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(make_icon)
    build_ico: Callable[..., bytes] = make_icon.build_ico
    source: Path = make_icon.SOURCE
    ico = build_ico(source.read_bytes(), sizes=(16, 256))
    assert struct.unpack_from("<HHH", ico) == (0, 1, 2)
    assert ico[6 + 16 + 16 : 6 + 16 + 16 + 8] == b"\x89PNG\r\n\x1a\n"
