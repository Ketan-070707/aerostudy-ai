"""Measure the search on the fictional corpus: recall at 5 on tests/fixtures/rag_eval.json.

A question counts as found when one of its expected units (document + page, slide, sheet
or section) is among the first five results. Out-of-corpus questions are not counted in
the recall (the assistant of lot 2-F decides when nothing answers).

Everything runs locally: the corpus is imported into a temporary folder (never the real
user data), and the embeddings come from the local Ollama with models already installed
(nothing is downloaded). Usage::

    uv run python scripts/eval_rag.py --model qwen3-embedding:0.6b --model bge-m3
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from aerostudy.ai.embeddings import Embedder, OllamaEmbedder
from aerostudy.database.service import DatabaseService
from aerostudy.documents.library import Library
from aerostudy.documents.ocr import find_engine
from aerostudy.rag import index as rag_index
from aerostudy.rag.index import SearchIndex, SearchResults

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "tests" / "fixtures" / "corpus"
EVAL = ROOT / "tests" / "fixtures" / "rag_eval.json"
TOP = 5
Unit = tuple[str, str, str]  # document, unit kind, reference


def units_of(results: SearchResults) -> list[Unit]:
    return [(h.original_name, h.unit_kind, h.unit_ref) for h in results.hits]


@dataclass
class Outcome:
    name: str
    found: int
    total: int
    latencies_ms: list[float]
    misses: list[str]
    index_s: float = 0.0
    model_ram_gb: float | None = None

    @property
    def recall(self) -> float:
        return self.found / self.total if self.total else 0.0


def questions(kind: str = "in_corpus") -> list[dict[str, object]]:
    data = json.loads(EVAL.read_text(encoding="utf-8"))
    return [q for q in data["questions"] if q["kind"] == kind]


def best_similarity(index: SearchIndex, question: str, embedder: Embedder) -> float:
    """Cosine of the closest passage: tells questions of the courses from the others."""
    hits = index.search(question, TOP, embedder=embedder).hits
    return max((h.similarity for h in hits if h.similarity is not None), default=-1.0)


def relevance(index: SearchIndex, embedder: Embedder) -> dict[str, list[float]]:
    """Best similarity of every question, in the courses and outside them."""
    return {
        kind: sorted(best_similarity(index, str(q["question"]), embedder) for q in questions(kind))
        for kind in ("in_corpus", "out_of_corpus")
    }


def expected_units(question: dict[str, object]) -> set[Unit]:
    expected = cast("list[dict[str, object]]", question["expected"])
    return {(str(e["document"]), str(e["unit"]), str(e["ref"])) for e in expected}


def measure(name: str, search: Callable[[str], list[Unit]]) -> Outcome:
    found = 0
    latencies: list[float] = []
    misses: list[str] = []
    items = questions()
    for question in items:
        text = str(question["question"])
        started = time.perf_counter()
        units = search(text)
        latencies.append((time.perf_counter() - started) * 1000)
        if expected_units(question) & set(units[:TOP]):
            found += 1
        else:
            misses.append(str(question["id"]))
    return Outcome(name, found, len(items), latencies, misses)


def loaded_model_ram_gb(base_url: str, model: str) -> float | None:
    """Memory Ollama reports for the loaded model (``/api/ps``), in GB."""
    try:
        with urllib.request.urlopen(base_url + "/api/ps", timeout=5) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError):
        return None
    for entry in payload.get("models", []):
        if entry.get("name") in (model, f"{model}:latest") or entry.get("model") == model:
            return round(int(entry.get("size", 0)) / 1e9, 2)
    return None


def noor_running() -> bool:
    """True when a process whose command line mentions Noor is running (Windows)."""
    if os.name != "nt":
        return False
    command = (
        "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'noor' } "
        "| Measure-Object | Select-Object -ExpandProperty Count"
    )
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        ).stdout.strip()
    except OSError:
        return False
    return out.isdigit() and int(out) > 1  # the PowerShell query itself matches once


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure the recall at 5 of the search.")
    parser.add_argument("--model", action="append", default=[], help="embedding model")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    parser.add_argument("--no-instruction", action="store_true", help="no query instruction")
    parser.add_argument("--output", type=Path, help="write the results as JSON")
    args = parser.parse_args()
    if args.no_instruction:
        rag_index.QUERY_INSTRUCTIONS.clear()

    workdir = Path(tempfile.mkdtemp(prefix="aerostudy-eval-"))
    os.environ["AEROSTUDY_DATA_DIR"] = str(workdir)
    database = DatabaseService(workdir / "aerostudy.db", workdir / "backups")
    database.open()
    try:
        library = Library(database.db, workdir / "documents", ocr=find_engine)
        started = time.perf_counter()
        for path in sorted(CORPUS.iterdir()):
            library.import_one(path)
        library.run_pending_ocr()  # what was left for later, as the app does at start
        import_s = time.perf_counter() - started
        waiting = len(library.pending_ocr())  # without Tesseract, scans stay without text
        index = SearchIndex(database.db)
        started = time.perf_counter()
        index.sync()
        sync_s = time.perf_counter() - started
        stats = index.stats()
        print(f"Corpus: {len(library.documents())} documents, {stats.passages} passages")
        print(f"Import and OCR {import_s:.1f} s, {waiting} document(s) still waiting for OCR")
        print(f"Cutting {sync_s * 1000:.0f} ms")

        def keywords(query: str) -> list[Unit]:
            return units_of(index.search(query, TOP))

        outcomes = [measure("keywords (FTS5)", keywords)]
        similarities: dict[str, dict[str, list[float]]] = {}
        outcomes[0].index_s = sync_s
        for model in args.model:
            embedder = OllamaEmbedder(args.ollama_url, model)
            started = time.perf_counter()
            index.embed_pending(embedder)
            index_s = time.perf_counter() - started
            ram = loaded_model_ram_gb(args.ollama_url, model)

            def fused(query: str, embedder: Embedder = embedder) -> list[Unit]:
                return units_of(index.search(query, TOP, embedder=embedder))

            def meaning(query: str, embedder: Embedder = embedder) -> list[Unit]:
                return units_of(index.search(query, TOP, embedder=embedder, keywords=False))

            searches: tuple[tuple[str, Callable[[str], list[Unit]]], ...] = (
                (f"meaning only ({model})", meaning),
                (f"fusion ({model})", fused),
            )
            for name, search in searches:
                outcome = measure(name, search)
                outcome.index_s, outcome.model_ram_gb = index_s, ram
                outcomes.append(outcome)
            scores = relevance(index, embedder)
            similarities[model] = scores
            inside, outside = scores["in_corpus"], scores["out_of_corpus"]
            print(
                f"{model}: best similarity, questions of the courses "
                f"{inside[0]:.3f} to {inside[-1]:.3f}; other questions "
                f"{outside[0]:.3f} to {outside[-1]:.3f}"
            )
    finally:
        database.close()
        shutil.rmtree(workdir, ignore_errors=True)

    noor = noor_running()
    print(f"Noor running: {'yes' if noor else 'no'}; query instruction: {not args.no_instruction}")
    print(f"{'Method':38} recall@5   median ms   index s   RAM GB   missed")
    for o in outcomes:
        ram = f"{o.model_ram_gb:.2f}" if o.model_ram_gb is not None else "-"
        print(
            f"{o.name:38} {o.found:2}/{o.total} {o.recall:5.0%}"
            f"   {statistics.median(o.latencies_ms):8.0f}   {o.index_s:7.1f}   {ram:>6}"
            f"   {','.join(o.misses)}"
        )
    if args.output:
        args.output.write_text(
            json.dumps(
                {
                    "noor_running": noor,
                    "query_instruction": not args.no_instruction,
                    "best_similarity": similarities,
                    "results": [
                        {
                            "method": o.name,
                            "found": o.found,
                            "total": o.total,
                            "recall_at_5": round(o.recall, 3),
                            "median_ms": round(statistics.median(o.latencies_ms), 1),
                            "index_s": round(o.index_s, 2),
                            "model_ram_gb": o.model_ram_gb,
                            "missed": o.misses,
                        }
                        for o in outcomes
                    ],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
