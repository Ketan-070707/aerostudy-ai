from types import SimpleNamespace
from typing import cast

import pytest

from aerostudy.voice.recognition import MAX_BYTES, Recognizer, VoiceError, model_path, recognize


@pytest.mark.parametrize("data", [b"", b"x", bytes(800), bytes(MAX_BYTES + 2)])
def test_bad_input(data: bytes) -> None:
    with pytest.raises(VoiceError):
        recognize(cast(Recognizer, object()), data, lambda: None)


def test_no_remote_name() -> None:
    with pytest.raises(VoiceError):
        model_path("../external")


def test_local_segments() -> None:
    def transcribe(audio: object, **kwargs: object) -> tuple[list[SimpleNamespace], None]:
        assert kwargs["language"] == "fr" and kwargs["vad_filter"]
        return [SimpleNamespace(text=" Un"), SimpleNamespace(text=" moment\n")], None

    model = cast(Recognizer, SimpleNamespace(transcribe=transcribe))
    assert recognize(model, b"aa" * 8000, lambda: None) == "Un moment"
