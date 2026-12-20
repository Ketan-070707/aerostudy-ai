"""Bounded in-memory French dictation. Never resolve a model name over the network."""

import sys
from collections.abc import Callable, Iterable
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from typing import Protocol

from aerostudy.core.errors import AeroStudyError

RATE = 16000
MAX_SECONDS = 30
MAX_BYTES = MAX_SECONDS * RATE * 2
SIZES = ("tiny", "base")


class VoiceError(AeroStudyError):
    default_message_key = "voice.failed"


class Segment(Protocol):
    text: str


class Recognizer(Protocol):
    def transcribe(self, audio: object, **kwargs: object) -> tuple[Iterable[Segment], object]: ...


def model_path(size: str) -> Path:
    if size not in SIZES:
        raise VoiceError(message_key="voice.install")
    return Path(sys.prefix) / "voice-models" / size


def available(size: str) -> bool:
    root = model_path(size)
    return find_spec("faster_whisper") is not None and all(
        (root / name).is_file()
        for name in ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt")
    )


def load(size: str) -> Recognizer:
    if not available(size):
        raise VoiceError(message_key="voice.install")
    try:
        cls = import_module("faster_whisper").WhisperModel
        return cls(
            str(model_path(size)),
            device="cpu",
            compute_type="int8",
            cpu_threads=4,
            local_files_only=True,
        )
    except (ImportError, ValueError, RuntimeError, OSError) as exc:
        raise VoiceError() from exc


def recognize(model: Recognizer, pcm: bytes, check: Callable[[], None]) -> str:
    import numpy as np

    check()
    if not 0 < len(pcm) <= MAX_BYTES or len(pcm) % 2:
        raise VoiceError(message_key="voice.silence")
    audio = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
    if np.max(np.abs(audio)) < 0.005:
        raise VoiceError(message_key="voice.silence")
    try:
        segments, _ = model.transcribe(
            audio, language="fr", beam_size=1, condition_on_previous_text=False, vad_filter=True
        )
        parts: list[str] = []
        for segment in segments:
            check()
            parts.append(segment.text)
    except (ValueError, RuntimeError, OSError) as exc:
        raise VoiceError() from exc
    check()
    text = " ".join("".join(parts).split())
    if not text:
        raise VoiceError(message_key="voice.silence")
    return text


# Twelve 32 ms Silero frames. Re-evaluate after four new frames.
WINDOW = 12 * 512 * 2
STEP = 4 * 512 * 2


def speech_detected(pcm: bytes) -> bool:
    """Detect speech without decoding words or loading a Whisper model."""
    import numpy as np

    if len(pcm) != WINDOW:
        return False
    samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
    if np.max(np.abs(samples)) < 0.005:
        return False
    try:
        detect = import_module("faster_whisper.vad").get_speech_timestamps
        return bool(detect(samples, threshold=0.65, min_speech_duration_ms=96, speech_pad_ms=0))
    except (ImportError, ValueError, RuntimeError, OSError) as exc:
        raise VoiceError() from exc
