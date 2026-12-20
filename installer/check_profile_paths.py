"""Reject local Windows profile paths in files and Python archives of a trusted build."""

from __future__ import annotations

import argparse
import importlib
from collections.abc import Iterator
from pathlib import Path
from typing import IO
from zipfile import ZipFile


def _patterns(profile: Path) -> tuple[bytes, ...]:
    path = str(profile).replace("/", "\\").rstrip("\\")
    if len(path) <= 3:
        raise ValueError("Expected a Windows profile directory")
    variants = (path, path.replace("\\", "/"), path.replace("\\", "\\\\"))
    return tuple(
        text.encode(encoding).lower() for text in variants for encoding in ("utf-8", "utf-16-le")
    )


def _check(data: bytes, patterns: tuple[bytes, ...]) -> None:
    lower = data.lower()
    if any(pattern in lower for pattern in patterns):
        # Do not echo the profile or potentially sensitive file names into logs.
        raise ValueError("Local profile path found in the Windows package")


def _scan(stream: IO[bytes], patterns: tuple[bytes, ...]) -> None:
    overlap = max(map(len, patterns)) - 1
    tail = b""
    while chunk := stream.read(1024 * 1024):
        data = tail + chunk
        _check(data, patterns)
        tail = data[-overlap:]


def _embedded(executable: Path) -> Iterator[bytes]:
    # Only the packaging environment has PyInstaller installed. Read raw bytes,
    # never import the bundled modules or execute their bytecode.
    readers = importlib.import_module("PyInstaller.archive.readers")
    bundle = readers.CArchiveReader(str(executable))
    found_python = False
    for name, info in bundle.toc.items():
        if info[-1] == "z":
            archive = bundle.open_embedded_archive(name)
            for module in archive.toc:
                data = archive.extract(module, raw=True)
                if data:
                    found_python = True
                    yield data
        else:
            yield bundle.extract(name)
    if not found_python:
        raise ValueError("Cannot verify the embedded Python archive")


def verify(package: Path, profile: Path) -> None:
    patterns = _patterns(profile)
    for path in package.rglob("*"):
        if not path.is_file():
            continue
        with path.open("rb") as stream:
            _scan(stream, patterns)
        if path.suffix.casefold() == ".zip":
            with ZipFile(path) as archive:
                for entry in archive.infolist():
                    with archive.open(entry) as member:
                        _scan(member, patterns)
    for data in _embedded(package / "AeroStudy.exe"):
        _check(data, patterns)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    verify(parser.parse_args().package, Path.home())
    print("Windows profile path check OK")
