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
NOTICE = re.compile(r"licen[cs]e|copying|copyright|notice|authors", re.I)


def _sources(tables: Path) -> set[Path]:
    """PyInstaller 6.22.3 stores Python modules and collected files in separate tables."""
    sources: set[Path] = set()
    for table, index in (("PYZ", 1), ("COLLECT", 0)):
        raw = (tables / f"{table}-00.toc").read_text(encoding="utf-8")
        rows = cast("list[tuple[str, str, str]]", ast.literal_eval(raw)[index])
        if not rows:
            raise ValueError(f"Empty {table} table")
        sources.update(Path(source) for _, source, _ in rows if source)
    return sources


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


def inventory(tables: Path) -> tuple[dict[str, Path], dict[str, object]]:
    sources = _sources(tables)
    files = {
        "AeroStudy/LICENSE": ROOT / "LICENSE",
        "Python/LICENSE.txt": Path(sys.base_prefix) / "LICENSE.txt",
    }
    for path in (ROOT / "src/aerostudy/assets").rglob("LICENSE-*.txt"):
        files[f"AeroStudy/{path.name}"] = path
    packages: dict[str, str] = {}
    missing: list[str] = []
    matched: set[Path] = set()
    for dist in distributions():
        base = Path(str(dist.locate_file("")))
        records = [Path(str(f)) for f in dist.files or ()]
        included = sources.intersection(base / record for record in records)
        # The executable also contains the PyInstaller bootloader.
        if not included and dist.name.lower() != "pyinstaller":
            continue
        matched.update(included)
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

    if not packages or any("site-packages" in p.parts for p in sources - matched):
        raise ValueError("Unmatched wheel sources. Use the original build environment.")
    native = sorted(
        {p.name for p in sources - matched if p.suffix.lower() in {".dll", ".pyd", ".exe"}}
    )
    return files, {
        "python": sys.version.split()[0],
        "distributions": packages,
        "without_notice": sorted(missing),
        "native_outside_wheels": native,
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
    files, metadata = inventory(tables)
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
