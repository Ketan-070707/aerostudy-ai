"""Prepare a self-contained Windows folder installer next to a checked application."""

import argparse
import hashlib
import json
from pathlib import Path


def prepare(package: Path, destination: Path) -> None:
    if package.name != "AeroStudy" or not (package / "AeroStudy.exe").is_file():
        raise ValueError("Expected the complete AeroStudy folder")
    if not (package / "NOTICES/inventory.json").is_file():
        raise ValueError("Missing notice inventory")
    if destination.resolve().is_relative_to(package.resolve()):
        raise ValueError("Keep the installer outside the application")
    files: dict[str, str] = {}
    for path in sorted(package.rglob("*")):
        if path.is_symlink() or path.is_junction():
            raise ValueError("Linked files are not allowed")
        if not path.is_file():
            continue
        if path.suffix.lower() in {".db", ".pyc", ".log", ".sqlite", ".sqlite3", ".key"}:
            raise ValueError(f"Unexpected package file: {path.name}")
        with path.open("rb") as stream:
            files[path.relative_to(package).as_posix()] = hashlib.file_digest(
                stream, "sha256"
            ).hexdigest()
    destination.mkdir(parents=True, exist_ok=True)
    index = destination / "AeroStudy-files.json"
    script = destination / "Install-AeroStudy.ps1"
    if index.exists() or script.exists():
        raise FileExistsError("Preserve the previous setup files")
    with index.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(files, out, sort_keys=True, indent=2)
        out.write("\n")
    with script.open("xb") as out:
        out.write(Path(__file__).with_name("install_folder.ps1").read_bytes())
    print(f"Prepared folder installation with {len(files)} files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--destination", type=Path)
    args = parser.parse_args()
    prepare(args.package, args.destination or args.package.parent)
