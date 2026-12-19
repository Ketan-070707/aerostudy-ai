"""Keep the QML runtime for WebEngine without the QML application tree or profilers."""

from pathlib import Path
from typing import cast

from PyInstaller.utils.hooks.qt import (  # pyright: ignore[reportMissingTypeStubs]
    add_qt6_dependencies,  # pyright: ignore[reportUnknownVariableType]
)

hiddenimports, binaries, datas = add_qt6_dependencies(__file__)
binaries = [
    entry
    for entry in cast("list[tuple[str, str]]", binaries)
    if Path(entry[0]).parent.name.casefold() != "qmltooling"
]
