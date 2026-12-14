# AeroStudy AI

> **🚧 Work in progress — phase 1 of 7.** The application foundation is being built. There are no study features yet. Everything below describes what runs today, then what is planned.

[Version française](README.fr.md)

AeroStudy AI is a Windows desktop app (Python + PySide6) meant to help an engineering student study: a course library, a local AI assistant that cites its sources, deterministic science engines (maths, aeronautics, strength of materials, electronics), spaced-repetition flashcards, mock exams, planning and grade averages.

I am a second-year student at IPSA (a French aerospace engineering school), and I am building it first for my own revision.

Principles: local-first and private by default (local AI through Ollama, no telemetry), numbers computed by deterministic engines and never by a language model alone, and nothing shown on screen that is not real.

## What works today

Only the foundation (phase 1, in progress):

- A main window with light and dark themes, a collapsible sidebar (Ctrl+B) and an AI badge that reports whether a local Ollama server really answers.
- An overview screen with real service status (AI, database, data folder) and actions that only appear when they are useful.
- A settings screen (Ctrl+,): general, appearance, local AI (lists the models actually installed), privacy (what is stored and where, ZIP export of all data, full deletion with a typed confirmation), data and backups (backup and restore from the interface), editable keyboard shortcuts, diagnostics (real memory and CPU use, data sizes, services, versions).
- A first-run assistant: language, theme, profile, detection of Ollama and Tesseract, model choice.
- A command palette (Ctrl+K), F1 shortcut help, toasts and a notification centre.
- Under the hood: local SQLite database (WAL) with Alembic migrations, a backup before every migration, a daily automatic backup with rotation; settings, logs with secret masking, French/English translations, cancellable background tasks.
- A Windows installer without uv (`Installer_AeroStudy.bat`): isolated environment, pinned dependencies with hashes, Desktop and Start menu shortcuts, data kept on update and on uninstall unless you choose otherwise.
- 327 automated tests (pytest, pytest-qt), ruff and pyright in strict mode, run locally with Python 3.13.

Phase 1 is complete; phase 2 (course library and assistant) comes next.

## Screenshots

| Overview (dark) | Settings (light) |
|---|---|
| ![Overview, dark theme](docs/screenshots/overview-dark-1280x800.png) | ![Settings, light theme](docs/screenshots/settings-light-1280x800.png) |

![Command palette, dark theme](docs/screenshots/palette-dark.png)

Captured with `scripts/screenshots.py` on a fresh, empty data folder.

## Roadmap (planned, not done)

| Phase | Planned content |
|---|---|
| 2 | Course library, text extraction, OCR, search, local AI assistant with citations |
| 3 | Science engines and labs: maths, aeronautics, strength of materials, electronics |
| 4 | FSRS flashcards, summary sheets and exports, exercises, mock exam mode |
| 5 | Grades and averages, planning, Pomodoro, calendar (ICS) import, full dashboard |
| 6 | Optional extensions: OpenAI / Anthropic APIs, voice, oral exam practice |
| 7 | Performance measurements, packaging, documentation, first public release |

Full specification (French): [`docs/SPEC.md`](docs/SPEC.md) · architecture: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · current state: [`docs/collaboration/PROJECT_STATE.md`](docs/collaboration/PROJECT_STATE.md).

## Install it (Windows)

Requires Windows 10/11 and [Python 3.13](https://www.python.org/downloads/windows/) with the `py` launcher. Clone or download this repository, then double-click `Installer_AeroStudy.bat` (about 80 MB downloaded from PyPI the first time). Start the app from the shortcut, or `Demarrer_AeroStudy.bat`. `Diagnostic_AeroStudy.bat` writes a shareable report without secrets; `Desinstaller_AeroStudy.bat` keeps your data unless you choose to delete it. The app runs from the cloned folder: do not move it after installing. Ollama and Tesseract are only checked, never installed.

## Run it in development

Requires Windows 10/11, Python 3.13 (3.12 supported) and [uv](https://docs.astral.sh/uv/). Ollama is optional: without it, the app says the local AI is unavailable.

```powershell
uv sync
uv run aerostudy
```

Checks:

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest -q
```

## How it is built

I develop this project with two AI assistants, **Claude Code** (main developer) and **ChatGPT** (reviewer and occasional developer on its own `codex/` branches). I write the specification, make the decisions, review and merge.

The shared rules are in [`CLAUDE.md`](CLAUDE.md) and [`AGENTS.md`](AGENTS.md). The hand-off between sessions happens in [`docs/collaboration/`](docs/collaboration/): project state, task list, decisions (ADRs), known bugs, test reports and the hand-off note written at the end of every session.

## Licence

MIT — see [`LICENSE`](LICENSE). Third-party components (Inter font, Lucide icons, Python libraries): [`docs/THIRD_PARTY_LICENSES.md`](docs/THIRD_PARTY_LICENSES.md).
