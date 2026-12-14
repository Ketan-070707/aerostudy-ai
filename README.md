# AeroStudy AI

> **Status: pre-alpha, nothing usable yet.** Phase 0 (architecture and decisions) is done; the application itself is built phase by phase (see `docs/SPEC.md` §11 and `docs/collaboration/PROJECT_STATE.md`).

AeroStudy AI is a Windows desktop app (Python + PySide6) that helps an engineering student study: course library, local AI assistant with verifiable citations, deterministic science engines (maths, aeronautics, strength of materials, electronics), spaced-repetition flashcards, mock exams, planning and grade averages.

Principles: local-first and private by default (local AI through Ollama, no telemetry), numbers computed by deterministic engines — never by a language model alone — and nothing shown that is not real.

- Specification (French): `docs/SPEC.md`
- Architecture: `docs/ARCHITECTURE.md`
- Decisions: `docs/collaboration/DECISIONS.md`
- Third-party licences: `docs/THIRD_PARTY_LICENSES.md`

## Development

Requires Windows, Python 3.13 (3.12 supported) and [uv](https://docs.astral.sh/uv/).

```powershell
uv sync
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest -q
```

## Licence

MIT — see `LICENSE`.
