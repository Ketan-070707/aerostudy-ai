"""Keep Qt's shared QML runtime for WebEngine, without the unused QML application tree."""

from PyInstaller.utils.hooks.qt import (  # pyright: ignore[reportMissingTypeStubs]
    add_qt6_dependencies,  # pyright: ignore[reportUnknownVariableType]
)

hiddenimports, binaries, datas = add_qt6_dependencies(__file__)
