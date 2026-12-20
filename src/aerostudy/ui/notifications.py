"""In-app notifications: a short-lived toast, plus a list kept in the notification centre.

Only real events notify (golden rule 1): a failed background task, a start-up problem, the
local AI going away or coming back. Successful routine tasks (status checks, automatic
backups) stay silent to avoid noise. The list lives for the session (at most
:data:`MAX_KEPT` entries); errors stay in the log as well.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Final

from PySide6.QtCore import QEvent, QObject, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QEnterEvent, QGuiApplication
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from aerostudy.ai.status import AiState, AiStatus
from aerostudy.core.tasks import TaskFinished, TaskState
from aerostudy.ui.components import ai_badge_text, attach_context_menu, set_tone
from aerostudy.ui.theme import Tokens, make_icon

if TYPE_CHECKING:
    from aerostudy.ui.context import UiContext

LEVELS: Final = ("info", "success", "warning", "error")
MAX_KEPT: Final = 100
TOAST_MS: Final = {"info": 5000, "success": 5000, "warning": 8000, "error": 10000}
MAX_TOASTS: Final = 3
_LEVEL_TONES: Final = {
    "info": "secondary",
    "success": "success",
    "warning": "warning",
    "error": "danger",
}


@dataclass
class Notification:
    level: str
    title: str
    message: str = ""
    created_at: datetime = field(default_factory=datetime.now)
    read: bool = False

    def __post_init__(self) -> None:
        if self.level not in LEVELS:
            raise ValueError(f"unknown notification level {self.level!r}")


class NotificationCenter(QObject):
    """Session list of notifications. Must be used from the UI thread."""

    added = Signal(object)  # Notification
    changed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._items: list[Notification] = []

    @property
    def items(self) -> list[Notification]:
        """Newest first."""
        return list(reversed(self._items))

    @property
    def unread(self) -> int:
        return sum(not n.read for n in self._items)

    def notify(self, level: str, title: str, message: str = "") -> Notification:
        item = Notification(level, title, message)
        self._items.append(item)
        del self._items[:-MAX_KEPT]
        self.added.emit(item)
        self.changed.emit()
        return item

    def mark_all_read(self) -> None:
        for item in self._items:
            item.read = True
        self.changed.emit()

    def clear(self) -> None:
        self._items.clear()
        self.changed.emit()


class NotificationSources(QObject):
    """Turns real events into notifications."""

    def __init__(self, ctx: UiContext, center: NotificationCenter) -> None:
        super().__init__(center)
        self._ctx = ctx
        self._center = center
        self._last_ai: AiState | None = None
        ctx.events.task_finished.connect(self.on_task_finished)
        ctx.ai.status_changed.connect(self.on_ai_status)

    def startup_notices(self, notices: list[str]) -> None:
        for notice in notices:
            self._center.notify("warning", self._ctx.t("notify.startup_title"), notice)

    def on_task_finished(self, event: TaskFinished) -> None:
        if event.state is not TaskState.FAILED:
            return
        key = event.message_key or "error.task_failed"
        message = self._ctx.t(key, **dict(event.params))
        self._center.notify("error", self._ctx.t("notify.task_failed", title=event.title), message)

    def on_ai_status(self, status: AiStatus) -> None:
        previous, self._last_ai = self._last_ai, status.state
        if previous is None or previous is status.state or status.state is AiState.CHECKING:
            return  # first answer: the badge already says it
        if previous is AiState.ACTIVE:
            url = self._ctx.services.config.settings.ai.ollama_url
            _text, _tone, explanation = ai_badge_text(self._ctx.services.translator, status, url)
            self._center.notify("warning", self._ctx.t("notify.ai_lost"), explanation)
        elif status.state is AiState.ACTIVE:
            self._center.notify("success", self._ctx.t("notify.ai_back"))


class _NotificationRow(QFrame):
    """One notification: coloured title, message, time; used by toasts and the centre."""

    def __init__(self, item: Notification, time_text: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.item = item
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        top = QHBoxLayout()
        self.title = QLabel(item.title)
        self.title.setObjectName("NotificationTitle")
        self.title.setWordWrap(True)
        set_tone(self.title, _LEVEL_TONES[item.level])
        when = QLabel(time_text)
        when.setObjectName("Caption")
        top.addWidget(self.title, 1, Qt.AlignmentFlag.AlignTop)
        top.addWidget(when, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(top)
        if item.message:
            self.message = QLabel(item.message)
            self.message.setWordWrap(True)
            self.message.setObjectName("Secondary")
            self.message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            layout.addWidget(self.message)


class Toast(QFrame):
    closed = Signal(object)

    def __init__(self, ctx: UiContext, item: Notification, parent: QWidget) -> None:
        super().__init__(parent)
        self.item = item
        self.setObjectName("Toast")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(360)
        self.setAccessibleName(item.title)
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 12, 8, 12)
        row.addWidget(_NotificationRow(item, item.created_at.strftime("%H:%M")), 1)
        close = QToolButton()
        close.setObjectName("IconButton")
        close.setIcon(make_icon("x", ctx.theme.tokens.text_secondary, 14))
        close.setToolTip(ctx.t("notify.close"))
        close.setAccessibleName(ctx.t("notify.close"))
        close.clicked.connect(self.dismiss)
        row.addWidget(close, 0, Qt.AlignmentFlag.AlignTop)
        attach_context_menu(self, lambda: [(ctx.t("notify.copy"), self.copy)])
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.dismiss)
        self.timer.start(TOAST_MS[item.level])

    def copy(self) -> None:
        text = "\n".join(t for t in (self.item.title, self.item.message) if t)
        QGuiApplication.clipboard().setText(text)

    def dismiss(self) -> None:
        self.timer.stop()
        self.hide()
        self.closed.emit(self)
        self.deleteLater()

    def enterEvent(self, event: QEnterEvent) -> None:  # noqa: N802 - Qt override
        self.timer.stop()  # keep it while the mouse is over it
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:  # noqa: N802 - Qt override
        self.timer.start(TOAST_MS[self.item.level])
        super().leaveEvent(event)


class ToastHost(QObject):
    """Stacks toasts at the bottom right of ``window``, newest at the bottom."""

    def __init__(self, ctx: UiContext, center: NotificationCenter, window: QWidget) -> None:
        super().__init__(window)
        self._ctx = ctx
        self._window = window
        self.toasts: list[Toast] = []
        center.added.connect(self.show_toast)
        window.installEventFilter(self)

    def show_toast(self, item: Notification) -> None:
        if self._window.property("focusMode"):
            return
        toast = Toast(self._ctx, item, self._window)
        toast.closed.connect(self._remove)
        self.toasts.append(toast)
        while len(self.toasts) > MAX_TOASTS:
            self.toasts[0].dismiss()
        toast.show()
        toast.raise_()
        self._layout()

    def _remove(self, toast: Toast) -> None:
        if toast in self.toasts:
            self.toasts.remove(toast)
            self._layout()

    def _layout(self) -> None:
        y = self._window.height() - 24
        for toast in reversed(self.toasts):
            # Height from the real width, so wrapped messages leave no gap.
            height = toast.heightForWidth(toast.width())
            toast.resize(toast.width(), height if height > 0 else toast.sizeHint().height())
            y -= toast.height()
            toast.move(QPoint(self._window.width() - toast.width() - 24, y))
            y -= 8

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt override
        if watched is self._window and event.type() == QEvent.Type.Resize:
            self._layout()
        return False


class NotificationButton(QToolButton):
    """Bell in the screen header; shows the number of unread notifications."""

    def __init__(self, ctx: UiContext, center: NotificationCenter) -> None:
        super().__init__()
        self._ctx = ctx
        self._center = center
        self.setObjectName("IconButton")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.panel = NotificationPanel(ctx, center, self)
        self.clicked.connect(self.open_panel)
        center.changed.connect(self._refresh)
        ctx.theme.changed.connect(self._on_theme)
        self._refresh()

    def _on_theme(self, _tokens: Tokens) -> None:
        self._refresh()

    def _refresh(self) -> None:
        unread = self._center.unread
        self.setIcon(make_icon("bell", self._ctx.theme.tokens.text_secondary))
        self.setText(str(unread) if unread else "")
        label = (
            self._ctx.t("notify.center_unread", count=unread)
            if unread
            else self._ctx.t("notify.center")
        )
        self.setToolTip(label)
        self.setAccessibleName(label)

    def open_panel(self) -> None:
        self.panel.rebuild()
        self.panel.adjustSize()
        below = self.mapToGlobal(QPoint(self.width(), self.height() + 6))
        self.panel.move(below.x() - self.panel.width(), below.y())
        self.panel.show()
        self._center.mark_all_read()


class NotificationPanel(QFrame):
    """Pop-up list of the session's notifications."""

    def __init__(
        self, ctx: UiContext, center: NotificationCenter, parent: QWidget | None = None
    ) -> None:
        # Still its own pop-up window, but owned by the bell: freed together with it.
        super().__init__(parent, Qt.WindowType.Popup)
        self._ctx = ctx
        self._center = center
        self.setObjectName("NotificationPanel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(380)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)
        header = QHBoxLayout()
        title = QLabel(ctx.t("notify.center"))
        title.setObjectName("CardTitle")
        self.clear_button = QPushButton(ctx.t("notify.clear"))
        self.clear_button.setObjectName("SecondaryButton")
        self.clear_button.clicked.connect(self._clear)
        header.addWidget(title, 1)
        header.addWidget(self.clear_button)
        layout.addLayout(header)
        self.list_area = QScrollArea()
        self.list_area.setWidgetResizable(True)
        self.list_area.setMaximumHeight(420)
        self.list_area.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        layout.addWidget(self.list_area)
        self.rows: list[_NotificationRow] = []
        self.empty = QLabel(ctx.t("notify.empty"))
        self.empty.setObjectName("Secondary")
        self.empty.setWordWrap(True)
        layout.addWidget(self.empty)
        ctx.theme.changed.connect(self._on_theme)

    def _on_theme(self, _tokens: Tokens) -> None:
        if self.isVisible():
            self.rebuild()

    def rebuild(self) -> None:
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 4, 0)
        column.setSpacing(12)
        self.rows = []
        for item in self._center.items:
            row = _NotificationRow(item, item.created_at.strftime("%H:%M"))
            self.rows.append(row)
            column.addWidget(row)
        column.addStretch(1)
        self.list_area.setWidget(body)
        has_items = bool(self.rows)
        self.list_area.setVisible(has_items)
        self.clear_button.setVisible(has_items)
        self.empty.setVisible(not has_items)

    def _clear(self) -> None:
        self._center.clear()
        self.rebuild()
        self.adjustSize()
