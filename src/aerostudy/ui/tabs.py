"""Work tabs: several documents or courses open side by side (docs/SPEC.md §7.1).

Ready and tested, but **not shown** yet: nothing can be opened in a tab before the library
(phase 2). Ketan chose to keep it hidden until then (lot B2); Ctrl+T and Ctrl+W stay
reserved in the shortcut registry so no other action can take them.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QTabWidget, QWidget


class TabWorkspace(QTabWidget):
    emptied = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setDocumentMode(True)
        self.setTabsClosable(True)
        self.setMovable(True)
        self._keys: dict[QWidget, str] = {}
        self.tabCloseRequested.connect(self.close_tab)

    def open_tab(self, key: str, widget: QWidget, title: str) -> int:
        """Show ``widget`` in a tab; an item already open (same ``key``) is just selected."""
        for existing, existing_key in self._keys.items():
            if existing_key == key:
                index = self.indexOf(existing)
                self.setCurrentIndex(index)
                widget.deleteLater()
                return index
        self._keys[widget] = key
        index = self.addTab(widget, title)
        self.setTabToolTip(index, title)
        self.setCurrentIndex(index)
        return index

    def keys(self) -> list[str]:
        return [self._keys[w] for w in (self.widget(i) for i in range(self.count())) if w]

    def close_tab(self, index: int) -> None:
        widget = self.widget(index)
        if widget is None:
            return
        self.removeTab(index)
        self._keys.pop(widget, None)
        widget.deleteLater()
        if self.count() == 0:
            self.emptied.emit()

    def close_current(self) -> bool:
        if self.count() == 0:
            return False
        self.close_tab(self.currentIndex())
        return True
