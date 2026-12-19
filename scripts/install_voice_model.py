"""Download one explicitly requested, pinned public model into the active environment."""

import argparse
import hashlib
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.request import urlopen

from aerostudy.voice.recognition import SIZES, model_path

REVISIONS = {
    "tiny": "d90ca5fe260221311c53c58e660288d3deb8d356",
    "base": "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66",
}
SHARED = {
    "tokenizer.json": "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
    "vocabulary.txt": "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
}
FILES = {
    "tiny": {
        **SHARED,
        "config.json": "a73a28cdfe1c43ccc7202fa333d1f89c202477271407ae9a7f19afa52039cac8",
        "model.bin": "dcb76c6586fc06cbdac6dd21f14cfd129cc4cdd9dce19bf4ffa62e59cbe6e6d1",
    },
    "base": {
        **SHARED,
        "config.json": "56a6d8110d311f19c8f0471e562832c7527f146b567275bfca59fcf7c184da9a",
        "model.bin": "d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9",
    },
}


def verify(path: Path, expected: str) -> None:
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"SHA-256 mismatch: {path.name}")


def install(size: str) -> None:
    if sys.prefix == sys.base_prefix:
        raise SystemExit("Use the AeroStudy virtual environment.")
    target = model_path(size)
    if target.exists():
        for name, digest in FILES[size].items():
            verify(target / name, digest)
        print(f"{size} OK")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(target.parent).free < 160_000_000:
        raise SystemExit("160 MB free space required.")
    url = f"https://huggingface.co/Systran/faster-whisper-{size}/resolve/{REVISIONS[size]}"
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / size
        stage.mkdir()
        for name, digest in FILES[size].items():
            path = stage / name
            with urlopen(f"{url}/{name}", timeout=60) as response, path.open("xb") as out:
                shutil.copyfileobj(response, out)
            verify(path, digest)
        stage.rename(target)
    print(f"{size} OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("size", choices=SIZES)
    install(parser.parse_args().size)
