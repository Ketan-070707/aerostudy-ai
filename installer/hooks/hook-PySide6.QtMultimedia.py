"""Use the Windows media backend without bundling the optional FFmpeg plugin."""

from pathlib import Path
from typing import cast

from PyInstaller.utils.hooks.qt import (  # pyright: ignore[reportMissingTypeStubs]
    add_qt6_dependencies,  # pyright: ignore[reportUnknownVariableType]
)

hiddenimports, binaries, datas = add_qt6_dependencies(__file__)
hiddenimports = [*cast("list[str]", hiddenimports), "PySide6.QtMultimediaWidgets"]
binaries = [
    entry
    for entry in cast("list[tuple[str, str]]", binaries)
    if Path(entry[0]).name.casefold() != "ffmpegmediaplugin.dll"
]
