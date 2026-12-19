"""Decimal grade input for exams and grade targets."""

from PySide6.QtWidgets import QDoubleSpinBox

from aerostudy.ui.theme import ThemeManager, Tokens, chevron


class ScoreInput(QDoubleSpinBox):
    def __init__(self, theme: ThemeManager) -> None:
        super().__init__()
        self._colors(theme.tokens)
        theme.changed.connect(self._colors)

    def _colors(self, tokens: Tokens) -> None:
        self.setStyleSheet(
            f"QDoubleSpinBox {{ background: {tokens.bg_elevated}; color: {tokens.text_primary}; "
            f"border: 1px solid {tokens.border}; border-radius: 7px; padding: 6px 22px 6px 10px; "
            "min-height: 20px; }"
            f"QDoubleSpinBox:focus {{ border-color: {tokens.accent}; }}"
            f"QDoubleSpinBox:disabled {{ color: {tokens.text_secondary}; }}"
            "QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {"
            "subcontrol-origin: border; width: 20px; border: none; background: transparent; }"
            "QDoubleSpinBox::up-button { subcontrol-position: top right; margin: 3px 4px 0 0; }"
            "QDoubleSpinBox::down-button { subcontrol-position: bottom right; margin:0 4px 3px 0; }"
            f'QDoubleSpinBox::up-arrow {{ image: url("{chevron("up", tokens)}");'
            "width: 11px; height: 11px; }"
            f'QDoubleSpinBox::down-arrow {{ image: url("{chevron("down", tokens)}");'
            "width: 11px; height: 11px; }"
        )
