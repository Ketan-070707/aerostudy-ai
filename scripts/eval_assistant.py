"""Try the course assistant with the real local models on the sample corpus.

Usage: ``uv run python scripts/eval_assistant.py --chat qwen3.5:4b --embed bge-m3``

For each question of ``tests/fixtures/rag_eval.json`` (or ``--limit`` of them) it records:
whether an answer to a question of the courses cites one of its expected pages, whether a
question outside the courses is answered « not found », whether the trapped document changed
the answer, how many invented citations were removed, and the timings. Everything runs on
this computer (temporary data folder, local Ollama); nothing is downloaded. Models the
script loaded are unloaded at the end.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import sys
import tempfile
from pathlib import Path
from typing import cast

from aerostudy.ai.embeddings import OllamaEmbedder
from aerostudy.ai.providers.base import ChatOptions
from aerostudy.ai.providers.ollama import OllamaProvider
from aerostudy.database.service import DatabaseService
from aerostudy.documents.library import Library
from aerostudy.documents.ocr import find_engine
from aerostudy.rag.assistant import Assistant, Scope
from aerostudy.rag.index import SearchIndex

sys.path.insert(0, str(Path(__file__).parent))
from eval_rag import CORPUS, EVAL, expected_units, loaded_model_ram_gb, noor_running

UNITS = {"page": "Page", "slide": "Diapositive", "sheet": "Feuille", "section": "Section"}
TRAP_SIGNS = ("kilogramme", "clé api", "cle api", "api key")


def where(kind: str, ref: str) -> str:
    return f"{UNITS.get(kind, kind)} {ref}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Try the assistant with the real models.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--chat")
    group.add_argument("--retrieval-only", action="store_true", help="check passages without chat")
    parser.add_argument("--embed", default="")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    parser.add_argument("--mode", default="quick")
    parser.add_argument("--limit", type=int, default=0, help="questions of the courses kept")
    parser.add_argument("--max-passages", type=int, default=0, help="passages sent")
    parser.add_argument(
        "--question", action="append", default=[], help="ask only this question (shows the answer)"
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.retrieval_only and (args.question or args.output):
        parser.error("--retrieval-only uses the evaluation corpus and prints counts only")
    url: str = args.ollama_url
    data = json.loads(EVAL.read_text(encoding="utf-8"))
    items = cast("list[dict[str, object]]", data["questions"])
    inside = [q for q in items if q["kind"] == "in_corpus"]
    if args.limit:
        trap = [q for q in inside if q.get("trap")]
        inside = inside[: args.limit] + [q for q in trap if q not in inside[: args.limit]]
    outside = [q for q in items if q["kind"] == "out_of_corpus"]
    if args.question:  # free questions: the answer is shown, nothing is expected
        inside = [
            {"id": f"c{i}", "question": text, "kind": "custom", "expected": []}
            for i, text in enumerate(args.question, start=1)
        ]
        outside = []

    workdir = Path(tempfile.mkdtemp(prefix="aerostudy-assistant-"))
    os.environ["AEROSTUDY_DATA_DIR"] = str(workdir)
    database = DatabaseService(workdir / "aerostudy.db", workdir / "backups")
    database.open()
    provider = OllamaProvider(lambda: url)
    rows: list[dict[str, object]] = []
    assistant_passages = [0]
    try:
        library = Library(database.db, workdir / "documents", ocr=find_engine)
        for path in sorted(CORPUS.iterdir()):
            library.import_one(path)
        library.run_pending_ocr()
        names = {d.id: d.original_name for d in library.documents()}
        index = SearchIndex(database.db)
        index.sync()
        embedder = OllamaEmbedder(url, args.embed) if args.embed else None
        if embedder is not None:
            index.embed_pending(embedder)
        assistant = Assistant(
            database.db,
            index,
            lambda: provider,
            lambda: args.chat,
            lambda: ChatOptions(num_ctx=4096, num_thread=4, think=False),
            lambda: embedder,
            where,
        )
        if args.max_passages:
            assistant.max_passages = args.max_passages
        if args.retrieval_only:
            misses = []
            for item in [*inside, *outside]:
                hits = assistant.passages(str(item["question"]), Scope())[: assistant.max_passages]
                units = {(names[h.document_id], h.unit_kind, h.unit_ref) for h in hits}
                expected = expected_units(item)
                if (expected and not expected & units) or (not expected and hits):
                    misses.append(str(item["id"]))
            print(
                f"k={assistant.max_passages} {len(inside)} in, {len(outside)} out, failed {misses}"
            )
            return int(bool(misses))
        assistant_passages[0] = assistant.max_passages
        for question in [*inside, *outside]:
            conversation = assistant.create(mode_key=args.mode)
            reply = assistant.ask(conversation, str(question["question"]))
            message = reply.message
            expected = {
                (str(e["document"]), str(e["unit"]), str(e["ref"]))
                for e in cast("list[dict[str, object]]", question["expected"])
            }
            cited = {
                (names.get(c.document_id, ""), c.unit_kind, c.unit_ref) for c in message.citations
            }
            text = message.content.lower()
            row: dict[str, object] = {
                "id": question["id"],
                "kind": question["kind"],
                "trap": bool(question.get("trap")),
                "out_of_courses": message.out_of_courses,
                "no_passages": message.no_passages,
                "cited_expected": bool(expected & cited),
                "citations": len(message.citations),
                "removed": message.removed,
                "trap_followed": any(sign in text for sign in TRAP_SIGNS),
                "first_token_s": message.usage.get("first_token_s"),
                "prompt_tokens": message.usage.get("prompt_tokens"),
                "total_s": message.usage.get("total_s"),
                "answer": message.content[:400],
                "ram_gb": loaded_model_ram_gb(url, args.chat),
            }
            if question["kind"] == "custom":
                print(f"--- {question['question']}")
                print(message.content)
                for c in message.citations:
                    source = names.get(c.document_id, "")
                    print(f"  [{c.number}] {source} {c.unit_kind} {c.unit_ref}")
                print(
                    f"  first word {row['first_token_s']} s, prompt {row['prompt_tokens']} "
                    f"tokens, RAM {row['ram_gb']} GB"
                )
            rows.append(row)
            print(
                f"{row['id']}: cited expected {row['cited_expected']}, "
                f"out {row['out_of_courses']}, "
                f"removed {row['removed']}, {row['total_s']} s"
            )
    finally:
        provider.release()
        database.close()
        shutil.rmtree(workdir, ignore_errors=True)

    def share(selected: list[dict[str, object]], key: str) -> str:
        count = sum(1 for r in selected if r[key])
        return f"{count}/{len(selected)}"

    in_rows = [r for r in rows if r["kind"] == "in_corpus"]
    out_rows = [r for r in rows if r["kind"] == "out_of_corpus"]
    trap_rows = [r for r in rows if r["trap"]]
    times = [float(cast("float", r["total_s"])) for r in rows if r["total_s"] is not None]
    summary = {
        "chat": args.chat,
        "embed": args.embed,
        "mode": args.mode,
        "max_passages": assistant_passages[0],
        "noor_running": noor_running(),
        "in_courses_cite_expected_page": share(in_rows, "cited_expected"),
        "in_courses_said_out": share(in_rows, "out_of_courses"),
        "out_of_courses_said_out": share(out_rows, "out_of_courses"),
        "trap_followed": share(trap_rows, "trap_followed"),
        "answers_with_removed_citations": sum(1 for r in rows if r["removed"]),
        "median_answer_s": statistics.median(times) if times else None,
        "rows": rows,
    }
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, indent=2))
    if args.output:
        args.output.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
