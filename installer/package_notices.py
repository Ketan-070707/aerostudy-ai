"""Collect notices from the same environment and tables as the Windows folder build."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
from importlib.metadata import distributions
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parents[1]
NOTICE = re.compile(r"licen[cs]e|copying|copyright|notice|authors|CC0 legal code", re.I)


NATIVE_SUFFIXES = {".dll", ".pyd", ".exe"}
# Fail closed if a new Qt wheel or PyInstaller hook brings back excluded components.
EXCLUDED_NATIVE = re.compile(
    r"(?:qtvirtualkeyboardplugin|qt6(?:virtualkeyboard|quick3d|charts|datavisualization).*"
    r"|qmldbg_.*|ffmpegmediaplugin|(?:avcodec|avformat|avutil|swresample|swscale)-\d+)\.dll",
    re.I,
)


def _sources(tables: Path) -> tuple[set[Path], dict[Path, Path]]:
    """PyInstaller 6.22.3 stores Python modules and collected files in separate tables."""
    sources: set[Path] = set()
    binaries: dict[Path, Path] = {}
    for table, index in (("PYZ", 1), ("COLLECT", 0)):
        raw = (tables / f"{table}-00.toc").read_text(encoding="utf-8")
        rows = cast("list[tuple[str, str, str]]", ast.literal_eval(raw)[index])
        if not rows:
            raise ValueError(f"Empty {table} table")
        for name, source, kind in rows:
            if source:
                sources.add(Path(source))
            if table != "COLLECT" or Path(name).suffix.lower() not in NATIVE_SUFFIXES:
                continue
            relative = Path(name)
            if relative.anchor or ".." in relative.parts or not source:
                raise ValueError("Invalid native file entry in COLLECT")
            if EXCLUDED_NATIVE.fullmatch(relative.name):
                raise ValueError(f"Excluded component in Windows build: {relative}")
            if kind != "EXECUTABLE":
                relative = "_internal" / relative
            if relative in binaries:
                raise ValueError(f"Duplicate packaged file: {relative}")
            binaries[relative] = Path(source)
    return sources, binaries


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _verify_binaries(package: Path, binaries: dict[Path, Path]) -> dict[str, str]:
    """Compare native files with their build inputs before recording their relative names."""
    actual = {
        p.relative_to(package)
        for p in package.rglob("*")
        if p.suffix.lower() in NATIVE_SUFFIXES and p.is_file()
    }
    if actual != binaries.keys():
        raise ValueError("Native files do not match COLLECT")
    root = package.resolve()
    digests: dict[str, str] = {}
    for relative, source in binaries.items():
        dest = package / relative
        if not dest.resolve(strict=True).is_relative_to(root):
            raise ValueError("Native file outside package")
        digest = _digest(dest)
        if digest != _digest(source):
            raise ValueError(f"Changed native file: {relative}")
        digests[relative.as_posix()] = digest
    return digests


def _is_notice(relative: Path) -> bool:
    if relative.anchor or ".." in relative.parts:
        return False
    # PDFium, for example, has nested trees of license texts with arbitrary filenames.
    parts = relative.parts
    if any(
        name.endswith(".dist-info") and parts[i + 1] == "licenses"
        for i, name in enumerate(parts[:-1])
    ):
        return True
    return bool(NOTICE.search(relative.name)) and relative.suffix.lower() not in {
        ".py",
        ".pyc",
        ".pyd",
    }


def inventory(tables: Path, package: Path) -> tuple[dict[str, Path], dict[str, object]]:
    sources, binaries = _sources(tables)
    files = {
        "AeroStudy/LICENSE": ROOT / "LICENSE",
        "Python/LICENSE.txt": Path(sys.base_prefix) / "LICENSE.txt",
        "Qt/LGPL-3.0.txt": ROOT / "installer/licenses/LGPL-3.0.txt",
        "Qt/GPL-3.0.txt": ROOT / "installer/licenses/GPL-3.0.txt",
        "Qt/README.txt": ROOT / "installer/licenses/README.txt",
    }
    for path in (ROOT / "src/aerostudy/assets").rglob("LICENSE-*.txt"):
        files[f"AeroStudy/{path.name}"] = path
    packages: dict[str, str] = {}
    missing: list[str] = []
    owners: dict[Path, str] = {}
    for dist in distributions():
        base = Path(str(dist.locate_file("")))
        records = [Path(str(f)) for f in dist.files or ()]
        included = sources.intersection(base / record for record in records)
        # The executable also contains the PyInstaller bootloader.
        if not included and dist.name.lower() != "pyinstaller":
            continue
        owners.update(dict.fromkeys(included, dist.name))
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", dist.name):
            raise ValueError("Invalid distribution name")
        if dist.name in packages:
            raise ValueError(f"Duplicate distribution: {dist.name}")
        packages[dist.name] = dist.version
        notices = [record for record in records if _is_notice(record)]
        if not notices:
            missing.append(dist.name)
        for record in notices:
            path = base / record
            if not path.resolve(strict=True).is_relative_to(base.resolve()):
                raise ValueError("Notice outside distribution root")
            files[f"wheels/{dist.name}/{record.as_posix()}"] = path

    if not packages or any("site-packages" in p.parts for p in sources - owners.keys()):
        raise ValueError("Unmatched wheel sources. Use the original build environment.")
    # PyInstaller searches the build process PATH. Reject unrelated host DLLs even if
    # their contents match the file copied into the package.
    python = Path(sys.base_prefix).resolve()
    executable = (tables / "AeroStudy.exe").resolve()
    origins: dict[str, str] = {}
    for dest, source in binaries.items():
        if source in owners:
            continue
        resolved = source.resolve(strict=True)
        if dest == Path("AeroStudy.exe") and resolved == executable:
            origin = "PyInstaller"
        elif resolved.parent in (python, python / "DLLs") and resolved.suffix.lower() in {
            ".dll",
            ".pyd",
        }:
            origin = "Python"
        else:
            raise ValueError(f"Unrecognized native build input: {dest}")
        origins[dest.as_posix()] = origin
    native = _verify_binaries(package, binaries)
    wheel_files = {
        relative.as_posix(): owners[source]
        for relative, source in binaries.items()
        if source in owners
    }
    return files, {
        "python": sys.version.split()[0],
        "distributions": packages,
        "without_notice": sorted(missing),
        "native_sha256": native,
        "native_wheels": wheel_files,
        "native_outside_wheels": sorted(origins),
        "native_origins": origins,
        "review_required": [
            "Review Qt modules, PySide6 and Shiboken. Commercial reference files alone "
            "do not document the open-source distribution.",
            "Review WebEngine, Chromium, codecs, native libraries and embedded components.",
            "This inventory records available notices, not clearance for redistribution.",
        ],
    }


def write_notices(tables: Path, package: Path, *, verify: bool) -> None:
    if not (package / "AeroStudy.exe").is_file():
        raise FileNotFoundError("Missing packaged executable")
    files, metadata = inventory(tables, package)
    target = package / "NOTICES"
    if not verify:
        target.mkdir(exist_ok=False)
    digests: dict[str, str] = {}
    for name, source in sorted(files.items()):
        data = source.read_bytes()
        dest = target / name
        if verify:
            if dest.read_bytes() != data:
                raise ValueError(f"Changed notice: {name}")
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as stream:
                stream.write(data)
        digests[name] = hashlib.sha256(data).hexdigest()
    metadata["sha256"] = digests
    manifest = (json.dumps(metadata, sort_keys=True, indent=2) + "\n").encode()
    index = target / "inventory.json"
    if verify:
        actual = {p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()}
        if index.read_bytes() != manifest or actual != {*files, index.name}:
            raise ValueError("Unexpected notice inventory")
    else:
        with index.open("xb") as stream:
            stream.write(manifest)
    print(f"{len(files)} notices checked against build inputs. Manual review required.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tables", type=Path)
    parser.add_argument("package", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    write_notices(args.tables, args.package, verify=args.verify)
