"""Windows benchmark. One clean interpreter per model, no audio files or microphone."""

import subprocess
import sys
from statistics import median
from time import perf_counter

from aerostudy.voice.recognition import RATE, SIZES, load, recognize

SPEAK = """
$ErrorActionPreference='Stop'
$v=New-Object -ComObject SAPI.SpVoice
$stream=New-Object -ComObject SAPI.SpMemoryStream
$fmt=New-Object -ComObject SAPI.SpAudioFormat
$fmt.Type=18
$stream.Format=$fmt
$v.AudioOutputStream=$stream
$v.Voice=$v.GetVoices("Language=40C").Item(0)
[void]$v.Speak("Comment calculer le moment d'une force par rapport à un axe ?")
if ($stream.Format.Type -ne 18) { throw "Expected 16 kHz mono PCM" }
$pcm=$stream.GetData()
[Console]::OpenStandardOutput().Write($pcm,0,$pcm.Length)
"""


def measure(size: str, pcm: bytes) -> None:
    import os

    start = perf_counter()
    model = load(size)
    loaded = perf_counter() - start
    times: list[float] = []
    for _ in range(3):
        start = perf_counter()
        text = recognize(model, pcm, lambda: None)
        times.append(round(perf_counter() - start, 3))
        print(text)
    peak = int(
        subprocess.check_output(
            [
                "powershell.exe",
                "-NoProfile",
                "-Command",
                f"(Get-Process -Id {os.getpid()}).PeakWorkingSet64",
            ]
        )
    )
    print(
        size,
        f"load={loaded:.3f}s",
        times,
        f"median={median(times)}s",
        f"peak={peak / 2**20:.1f} MiB",
    )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        sample = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", SPEAK])
        print(f"PCM {len(sample) / (2 * RATE):.2f}s", flush=True)
        for size in SIZES:
            subprocess.run([sys.executable, __file__, size], input=sample, check=True)
    else:
        measure(sys.argv[1], sys.stdin.buffer.read())
