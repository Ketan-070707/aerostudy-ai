"""Measure the local chat model on this computer: first word, speed, memory, Stop delay.

Usage: ``uv run python scripts/measure_chat.py --model qwen3.5:4b``

Talks to the local Ollama only, with short fixed questions (no document is sent). The model
must already be installed: nothing is downloaded. Each run says whether Noor was running
(CLAUDE.md: every measurement states it). Models this script loaded are unloaded at the end;
a model another application loaded (Noor) is left as it is (ADR-008).
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import threading
import time
from pathlib import Path

from aerostudy.ai.providers.base import Cancellation, ChatMessage, ChatOptions
from aerostudy.ai.providers.ollama import OllamaProvider, same_model
from aerostudy.core.errors import TaskCancelledError

sys.path.insert(0, str(Path(__file__).parent))
from eval_rag import noor_running

QUESTIONS = (
    "En deux phrases, qu'est-ce que la portance d'une aile d'avion ?",
    "Explique en trois phrases comment calculer le moment d'une force par rapport à un point.",
    "Donne en deux phrases la définition de l'atmosphère standard internationale.",
)
ANSWER_TOKENS = 200


def memory_of(provider: OllamaProvider, model: str) -> int | None:
    found = [m for m in provider.loaded() if same_model(m.name, model)]
    return found[0].size_bytes if found else None


def stop_delay(provider: OllamaProvider, model: str, options: ChatOptions) -> float:
    """Seconds between Stop and the end of the call, stopped after the first words."""
    cancel = Cancellation()
    stopped_at: list[float] = []

    def stop(_text: str) -> None:
        if not stopped_at:
            stopped_at.append(time.perf_counter())
            threading.Thread(target=cancel.cancel).start()

    try:
        provider.chat(
            model, [ChatMessage("user", QUESTIONS[1])], options=options, on_text=stop, cancel=cancel
        )
    except TaskCancelledError:
        return time.perf_counter() - stopped_at[0]
    raise RuntimeError("the answer was not stopped")


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure the local chat model.")
    parser.add_argument("--model", required=True)
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    model: str = args.model
    url: str = args.ollama_url
    provider = OllamaProvider(lambda: url)
    noor = noor_running()
    installed = [m.name for m in provider.models()]
    if not any(same_model(model, m) for m in installed):
        print(f"{model} is not installed: nothing is downloaded by this script.")
        return 1
    already = memory_of(provider, model) is not None
    print(f"Noor running: {'yes' if noor else 'no'}; {model} already in memory: {already}")
    options = ChatOptions(num_ctx=4096, num_thread=4, think=False, num_predict=ANSWER_TOKENS)
    runs: list[dict[str, float | int | None]] = []
    for number, question in enumerate(QUESTIONS, 1):
        result = provider.chat(model, [ChatMessage("user", question)], options=options)
        usage = result.usage
        run: dict[str, float | int | None] = {
            "first_token_s": usage.first_token_s,
            "total_s": round(usage.total_s, 2),
            "load_s": round(usage.load_s, 2),
            "tokens_per_s": None if usage.tokens_per_s is None else round(usage.tokens_per_s, 1),
            "prompt_tokens": usage.prompt_tokens,
            "answer_tokens": usage.answer_tokens,
        }
        runs.append(run)
        print(f"run {number}: {run}")
    ram = memory_of(provider, model)
    delay = stop_delay(provider, model, options)
    warm = [r for r in runs[1:] if r["first_token_s"] is not None]
    summary = {
        "model": model,
        "noor_running": noor,
        "already_in_memory": already,
        "cold_first_token_s": runs[0]["first_token_s"],
        "warm_first_token_median_s": statistics.median(
            [float(r["first_token_s"] or 0) for r in warm]
        )
        if warm
        else None,
        "tokens_per_s_median": statistics.median([float(r["tokens_per_s"] or 0) for r in runs]),
        "ram_bytes": ram,
        "stop_delay_s": round(delay, 3),
        "runs": runs,
    }
    print(json.dumps(summary, indent=2))
    if args.output:
        args.output.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    freed = provider.release()
    print(f"Unloaded: {', '.join(freed) or 'nothing (not loaded by this script)'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
