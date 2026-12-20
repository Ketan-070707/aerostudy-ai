"""One explicit local capture. Closing the dialog always discards pending audio."""

import ctypes
import logging
import sys
from ctypes import wintypes
from importlib.util import find_spec
from queue import Empty, Queue
from typing import TYPE_CHECKING

from PySide6.QtCore import QByteArray, QIODevice, QTimer, Signal
from PySide6.QtGui import QHideEvent
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QVBoxLayout, QWidget

from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.ui.components import plain_label, primary_button, secondary_button, set_tone
from aerostudy.ui.context import UiContext
from aerostudy.voice.recognition import (
    MAX_BYTES,
    MAX_SECONDS,
    RATE,
    SIZES,
    STEP,
    WINDOW,
    available,
    load,
    recognize,
    speech_detected,
)

if TYPE_CHECKING:
    from PySide6.QtMultimedia import QAudioSource

_log = logging.getLogger(__name__)
_HOTKEY = 0x4A11
_WM_HOTKEY = 0x0312


def hotkey(hwnd: int, enable: bool) -> bool:
    if sys.platform != "win32":
        return False
    user = ctypes.windll.user32
    handle = wintypes.HWND(hwnd)
    if enable:
        # MOD_CONTROL | MOD_ALT | MOD_NOREPEAT
        return bool(user.RegisterHotKey(handle, _HOTKEY, 0x4003, ord("M")))
    return bool(user.UnregisterHotKey(handle, _HOTKEY))


class Dictation(QDialog):
    def __init__(self, parent: QWidget, ctx: UiContext) -> None:
        super().__init__(parent)
        self.ctx = ctx
        t = ctx.t
        self.setWindowTitle(t("voice.dictate"))
        self.setMinimumWidth(480)
        self.task: TaskHandle[str] | None = None
        self.audio: QAudioSource | None = None
        self.stream: QIODevice | None = None
        self.registered = False
        self.pcm = bytearray()
        self.text = ""
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.finish_capture)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)
        self.note = plain_label(t("voice.note"))
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.models = QComboBox()
        self.models.setAccessibleName(t("voice.model"))
        for size in SIZES:
            if available(size):
                self.models.addItem(size)
        layout.addWidget(self.models)
        self.status = plain_label(t("voice.off") if self.models.count() else t("voice.install"))
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        actions = QHBoxLayout()
        actions.addStretch()
        cancel = secondary_button(t("plan.cancel"), self.reject)
        cancel.setDefault(True)
        actions.addWidget(cancel)
        self.button = primary_button(t("voice.start"), self.toggle)
        self.button.setAutoDefault(False)
        self.button.setEnabled(bool(self.models.count()))
        actions.addWidget(self.button)
        layout.addLayout(actions)
        ctx.events.task_finished.connect(self.on_result)

    def nativeEvent(  # noqa: N802
        self, event_type: QByteArray | bytes | bytearray | memoryview, message: int, /
    ) -> object:
        if self.registered and event_type == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == _WM_HOTKEY and msg.wParam == _HOTKEY:
                self.reject()
                return True, 0
        return super().nativeEvent(event_type, message)

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802
        self.release()
        super().hideEvent(event)

    def release(self) -> None:
        self.timer.stop()
        audio, self.audio = self.audio, None
        self.stream = None
        if audio is not None:
            audio.reset()
            audio.deleteLater()
        self.pcm.clear()
        if self.task:
            self.task.cancel()
            self.task = None
        if self.registered:
            self.registered = False
            if not hotkey(int(self.winId()), False):
                _log.warning("Unable to unregister microphone shortcut")
        self.models.setEnabled(True)
        self.button.setText(self.ctx.t("voice.start"))
        set_tone(self.status, "secondary")

    def fail(self, key: str) -> None:
        _log.warning("Dictation unavailable (%s)", key)
        self.release()
        self.status.setText(self.ctx.t(key))
        set_tone(self.status, "warning")

    def toggle(self) -> None:
        if self.audio is not None:
            self.finish_capture()
            return
        if self.task or not self.button.isEnabled():
            return
        self.registered = hotkey(int(self.winId()), True)
        if not self.registered:
            self.fail("voice.shortcut")
            return
        try:
            self.open_input()
        except (RuntimeError, ImportError, OSError):
            self.fail("voice.device")

    def open_input(self) -> None:
        from PySide6.QtMultimedia import QAudioFormat, QAudioSource, QMediaDevices, QtAudio

        device = QMediaDevices.defaultAudioInput()
        fmt = QAudioFormat()
        fmt.setChannelCount(1)
        fmt.setSampleRate(RATE)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        if device.isNull() or not device.isFormatSupported(fmt):
            self.fail("voice.device")
            return
        audio = QAudioSource(device, fmt, self)
        self.audio = audio
        self.stream = audio.start()
        if not self.stream or audio.error() != QtAudio.Error.NoError:
            self.fail("voice.device")
            return

        def state_changed(state: QtAudio.State) -> None:
            if self.audio is audio and state == QtAudio.State.StoppedState:
                self.fail("voice.device")

        audio.stateChanged.connect(state_changed)
        self.stream.readyRead.connect(self.consume)
        self.models.setEnabled(False)
        self.button.setText(self.ctx.t("voice.finish"))
        self.status.setText(self.ctx.t("voice.listening"))
        set_tone(self.status, "danger")
        self.timer.start(MAX_SECONDS * 1000)

    def consume(self) -> None:
        if self.stream is not None:
            self.pcm.extend(self.stream.read(MAX_BYTES - len(self.pcm)).data())
            if len(self.pcm) >= MAX_BYTES:
                self.finish_capture()

    def finish_capture(self) -> None:
        if self.audio is None:
            return
        data = bytes(self.pcm)
        size = self.models.currentText()
        self.release()
        if not data:
            self.fail("voice.silence")
            return
        self.button.setEnabled(False)
        self.models.setEnabled(False)
        self.status.setText(self.ctx.t("voice.working"))

        def work(task: TaskContext) -> str:
            task.check_cancelled()
            return recognize(load(size), data, task.check_cancelled)

        self.task = self.ctx.services.tasks.submit(self.ctx.t("voice.dictate"), work)

    def on_result(self, event: TaskFinished) -> None:
        if self.task is None or self.task.task_id != event.task_id:
            return
        job, self.task = self.task, None
        if event.state == TaskState.SUCCEEDED:
            self.text = job.result()
            self.accept()
        else:
            self.button.setEnabled(True)
            self.fail(event.message_key or "voice.failed")


class Interruption(Dictation):
    """Stop a sheet reader on speech. A rolling window replaces full dictation."""

    listening = Signal()
    failed = Signal()

    def __init__(self, parent: QWidget, ctx: UiContext) -> None:
        super().__init__(parent, ctx)
        self.setWindowTitle(ctx.t("voice.interrupt"))
        self.note.setText(ctx.t("voice.headset"))
        self.models.hide()
        self.button.setText(ctx.t("voice.both"))
        installed = find_spec("faster_whisper") is not None
        self.button.setEnabled(installed)
        self.status.setText(ctx.t("voice.off" if installed else "voice.missingVAD"))
        self.frames: Queue[bytes] = Queue(maxsize=1)
        self.fresh = 0

    def open_input(self) -> None:
        super().open_input()
        if self.audio is not None:
            self.timer.stop()
            self.button.setText(self.ctx.t("voice.stop"))
            frames = self.frames

            def work(task: TaskContext) -> str:
                while True:
                    task.check_cancelled()
                    try:
                        frame = frames.get(timeout=0.1)
                    except Empty:
                        continue
                    if speech_detected(frame):
                        return "speech"

            self.task = self.ctx.services.tasks.submit(self.ctx.t("voice.interrupt"), work)
            self.listening.emit()

    def release(self) -> None:
        super().release()
        self.frames = Queue(maxsize=1)
        self.fresh = 0

    def finish_capture(self) -> None:
        self.accept()

    def fail(self, key: str) -> None:
        super().fail(key)
        self.button.setText(self.ctx.t("voice.both"))
        self.fresh = 0
        self.failed.emit()

    def consume(self) -> None:
        if self.stream is None:
            return
        block = self.stream.readAll().data()
        self.fresh += len(block)
        self.pcm.extend(block)
        del self.pcm[:-WINDOW]
        if self.fresh < STEP or len(self.pcm) < WINDOW:
            return
        self.fresh = 0
        if not self.frames.full():
            self.frames.put_nowait(bytes(self.pcm))

    def on_result(self, event: TaskFinished) -> None:
        if self.task is None or self.task.task_id != event.task_id:
            return
        job, self.task = self.task, None
        if event.state != TaskState.SUCCEEDED:
            self.fail("voice.detectorError")
        elif job.result():
            self.accept()
