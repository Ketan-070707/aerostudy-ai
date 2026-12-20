"""Collapsible sidebar: brand, grouped navigation (existing screens only), profile card."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from PySide6.QtCore import QEasingCurve, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from aerostudy.ui.screens import ScreenSpec, bottom_screens, screens_by_group
from aerostudy.ui.theme import Tokens, make_icon

if TYPE_CHECKING:
    from aerostudy.ui.context import UiContext

EXPANDED_WIDTH: Final = 220
COLLAPSED_WIDTH: Final = 64


class NavButton(QPushButton):
    def __init__(self, spec: ScreenSpec, label: str) -> None:
        super().__init__(label)
        self.spec = spec
        self.label = label
        self.setObjectName("NavButton")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setIconSize(QSize(18, 18))
        self.setAccessibleName(label)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_compact(self, compact: bool) -> None:
        self.setText("" if compact else self.label)
        self.setToolTip(self.label if compact else "")


class Sidebar(QWidget):
    screen_selected = Signal(str)
    collapsed_changed = Signal(bool)

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx
        self.setObjectName("Sidebar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(EXPANDED_WIDTH)
        self._collapsed = False
        self._animation = QVariantAnimation(self)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animation.valueChanged.connect(self._set_width)
        self._animation.finished.connect(self._after_animation)

        self._column = layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 16, 12, 12)
        layout.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.logo = QLabel("A")
        self.logo.setObjectName("SidebarLogo")
        self.logo.setFixedSize(28, 28)
        self.logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo.setAccessibleName(ctx.t("app.name"))
        self.brand = QLabel(ctx.t("app.short_name"))
        self.brand.setObjectName("SidebarBrand")
        self.toggle_button = QToolButton()
        self.toggle_button.setObjectName("IconButton")
        self.toggle_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_button.setIconSize(QSize(18, 18))
        self.toggle_button.clicked.connect(self.toggle)
        top.addWidget(self.logo)
        top.addWidget(self.brand, 1)
        top.addWidget(self.toggle_button)
        layout.addLayout(top)
        layout.addSpacing(16)

        self.section_labels: list[QLabel] = []
        self.buttons: dict[str, NavButton] = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        workspace = QLabel(ctx.t("sidebar.workspace").upper())
        workspace.setObjectName("SidebarSection")
        self.section_labels.append(workspace)
        layout.addWidget(workspace)
        layout.addSpacing(4)
        for group, specs in screens_by_group():
            title = QLabel(ctx.t(f"nav.group.{group}").upper())
            title.setObjectName("SidebarSection")
            self.section_labels.append(title)
            layout.addSpacing(8)
            layout.addWidget(title)
            for spec in specs:
                button = NavButton(spec, ctx.t(spec.label_key))
                button.clicked.connect(
                    lambda _checked=False, sid=spec.screen_id: self.screen_selected.emit(sid)
                )
                self._group.addButton(button)
                self.buttons[spec.screen_id] = button
                layout.addWidget(button)
        layout.addStretch(1)
        for spec in bottom_screens():
            button = NavButton(spec, ctx.t(spec.label_key))
            button.clicked.connect(
                lambda _checked=False, sid=spec.screen_id: self.screen_selected.emit(sid)
            )
            self._group.addButton(button)
            self.buttons[spec.screen_id] = button
            layout.addWidget(button)
        layout.addSpacing(8)

        self.profile = self._build_profile()
        layout.addWidget(self.profile)
        ctx.settings.changed.connect(self._on_settings_changed)

        self._update_texts()
        ctx.theme.changed.connect(self._on_theme)
        self._on_theme(ctx.theme.tokens)

    def _build_profile(self) -> QWidget:
        card = QWidget()
        card.setObjectName("ProfileCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        row = QHBoxLayout(card)
        row.setContentsMargins(8, 8, 8, 8)
        row.setSpacing(8)
        self.avatar = QLabel()
        self.avatar.setObjectName("Avatar")
        self.avatar.setFixedSize(30, 30)
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        self.profile_name = QLabel()
        self.profile_name.setObjectName("ProfileName")
        self.profile_detail = QLabel()
        self.profile_detail.setObjectName("ProfileDetail")
        self.profile_detail.setToolTip(self._ctx.t("profile.local_tooltip"))
        texts.addWidget(self.profile_name)
        texts.addWidget(self.profile_detail)
        row.addWidget(self.avatar)
        row.addLayout(texts, 1)
        self._profile_card = card
        self.refresh_profile()
        return card

    def _on_settings_changed(self, _old: object, _new: object) -> None:
        self.refresh_profile()

    def refresh_profile(self) -> None:
        """Show the profile from the settings (first name, year, track): never invented."""
        general = self._ctx.services.config.settings.general
        name = general.first_name or self._ctx.t("profile.incomplete")
        self.avatar.setText(general.first_name[:1].upper() if general.first_name else "?")
        self.profile_name.setText(name)
        details = [d for d in (general.study_year, general.study_track) if d]
        details.append(self._ctx.t("profile.local"))
        self.profile_detail.setText(" · ".join(details))
        self._profile_card.setToolTip(f"{name} · {self.profile_detail.text()}")

    def _set_width(self, value: object) -> None:
        if isinstance(value, int | float):
            self.setFixedWidth(int(value))

    @property
    def collapsed(self) -> bool:
        return self._collapsed

    def select(self, screen_id: str) -> None:
        self.buttons[screen_id].setChecked(True)

    def toggle(self) -> None:
        self.set_collapsed(not self._collapsed)

    def set_collapsed(self, collapsed: bool, animate: bool = True) -> None:
        if (
            collapsed == self._collapsed
            and self._animation.state() != self._animation.State.Running
        ):
            return
        self._collapsed = collapsed
        target = COLLAPSED_WIDTH if collapsed else EXPANDED_WIDTH
        duration = self._ctx.theme.animation_ms if animate else 0
        if not collapsed:
            self._update_texts()  # show the labels while the sidebar grows
        self._animation.stop()
        if duration <= 0:
            self.setFixedWidth(target)
            self._after_animation()
        else:
            self._animation.setDuration(duration)
            self._animation.setStartValue(self.width())
            self._animation.setEndValue(target)
            self._animation.start()
        self.collapsed_changed.emit(collapsed)

    def _after_animation(self) -> None:
        self._update_texts()

    def _update_texts(self) -> None:
        compact = self._collapsed
        self.brand.setVisible(not compact)
        self.logo.setVisible(not compact)  # 64 px: only the expand button fits
        self._fit_height()
        for button in self.buttons.values():
            button.set_compact(compact)
        self.profile_name.setVisible(not compact)
        self.profile_detail.setVisible(not compact)
        key = "sidebar.expand" if compact else "sidebar.collapse"
        self.toggle_button.setToolTip(self._ctx.t(key))
        self.toggle_button.setAccessibleName(self._ctx.t(key))
        self._refresh_toggle_icon()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        if event.oldSize().height() != event.size().height():
            self._fit_height()

    def _fit_height(self) -> None:
        # Keep all destinations and the profile visible on short displays.
        short = self.height() < 760
        self._column.setSpacing(2 if short else 4)
        for label in self.section_labels:
            label.setVisible(not self._collapsed and not short)

    def _refresh_toggle_icon(self) -> None:
        name = "panel-left-open" if self._collapsed else "panel-left-close"
        self.toggle_button.setIcon(make_icon(name, self._ctx.theme.tokens.text_secondary))

    def _on_theme(self, tokens: Tokens) -> None:
        for button in self.buttons.values():
            button.setIcon(make_icon(button.spec.icon, tokens.text_secondary))
        self._refresh_toggle_icon()
