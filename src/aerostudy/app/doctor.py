"""Text diagnostics report: ``python -m aerostudy.app.doctor`` (``Diagnostic_AeroStudy.bat``).

Read-only: it starts no service, migrates nothing and writes only the report itself
(``diagnostic.txt`` in the data folder, when that folder exists). Secrets are masked and the
Windows user folder is replaced by ``%USERPROFILE%``, so the report can be shared.
The installer also runs it to check that the environment works: the exit code is 1 when a
required package cannot be imported.
"""

from __future__ import annotations

import importlib
import io
import json
import sqlite3
import sys
from collections.abc import Callable, Sequence
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Final

from aerostudy.ai.status import AiState, AiStatus, check_ollama
from aerostudy.core.config import Settings, settings_from_dict
from aerostudy.core.diagnostics import (
    SIZE_GROUPS,
    data_sizes,
    disk_free,
    human_size,
    versions,
)
from aerostudy.core.i18n import Translator
from aerostudy.core.logs import redact, safe_url
from aerostudy.core.paths import AppPaths
from aerostudy.documents.tesseract import find_tesseract

REPORT_NAME: Final = "diagnostic.txt"
LOG_TAIL_LINES: Final = 30
# Imported by the application at start: if one fails, AeroStudy cannot open.
REQUIRED_MODULES: Final = (
    "PySide6.QtWidgets",
    "PySide6.QtSvg",
    "sqlalchemy",
    "alembic",
    "pypdfium2",
    "docx",
    "pptx",
    "openpyxl",
    "pdfplumber",
    "PIL",
)


@dataclass(frozen=True)
class Report:
    text: str
    missing: list[str]  # required modules that cannot be imported


def read_settings(paths: AppPaths) -> tuple[Settings, str]:
    """Settings without side effects (no copy of a broken file), and a status key."""
    try:
        raw: object = json.loads(paths.config_file.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return Settings(), "doctor.settings_absent"
    except (OSError, ValueError):
        return Settings(), "doctor.settings_unreadable"
    settings, issues = settings_from_dict(raw)
    return settings, "doctor.settings_issues" if issues else "doctor.settings_ok"


def database_revision(database: Path) -> str | None:
    """Schema revision read in read-only mode; ``None`` if the file is absent."""
    if not database.exists():
        return None
    uri = database.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=2)) as conn:  # "with" alone keeps it open
        row = conn.execute("SELECT version_num FROM alembic_version").fetchone()
    return str(row[0]) if row else ""


def missing_modules(modules: Sequence[str] | None = None) -> list[str]:
    missing: list[str] = []
    for name in REQUIRED_MODULES if modules is None else modules:
        try:
            importlib.import_module(name)
        except ImportError:
            missing.append(name)
    return missing


def log_tail(log_file: Path, lines: int = LOG_TAIL_LINES) -> list[str]:
    try:
        text = log_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    return text.splitlines()[-lines:]


def hide_home(text: str, home: Path | None = None) -> str:
    folder = str(home or Path.home())
    return text.replace(folder, "%USERPROFILE%") if len(folder) > 3 else text


def build_report(
    paths: AppPaths,
    check_ai: Callable[[str, str], AiStatus] = check_ollama,
    now: datetime | None = None,
) -> Report:
    settings, settings_status = read_settings(paths)
    tr = Translator(settings.general.language)
    t = tr.t
    english = tr.language == "en"
    lines: list[str] = [t("doctor.title"), t("doctor.generated", date=_stamp(now))]

    def section(title: str) -> None:
        lines.extend(["", f"[{title}]"])

    def row(label: str, value: str) -> None:
        lines.append(f"  {label} : {value}" if not english else f"  {label}: {value}")

    section(t("doctor.install"))
    row(t("doctor.python"), f"{sys.version.split()[0]} ({sys.executable})")
    row(t("doctor.environment"), sys.prefix)
    row(t("doctor.code"), str(Path(__file__).resolve().parents[1]))
    missing = missing_modules()
    row(t("doctor.packages"), t("doctor.packages_ok") if not missing else ", ".join(missing))

    section(t("diag.versions"))
    for name, version in versions():
        row(name, version)
    try:
        from PySide6 import __version__ as pyside_version  # imported here: it may be missing
    except ImportError:
        pyside_version = t("diag.unavailable")
    row("PySide6", pyside_version)

    section(t("diag.data"))
    row(t("doctor.data_dir"), str(paths.data_dir))
    if paths.data_dir.exists():
        sizes = data_sizes(paths)
        row(t("diag.size.total"), human_size(sum(sizes.values()), english))
        for group in SIZE_GROUPS:
            row(t(f"diag.size.{group}"), human_size(sizes[group], english))
    else:
        row(t("diag.size.total"), t("doctor.data_absent"))
    free = disk_free(paths.data_dir if paths.data_dir.exists() else Path(paths.data_dir.anchor))
    free_text = human_size(free, english) if free is not None else t("diag.unavailable")
    row(t("diag.size.free"), free_text)
    row(t("doctor.settings"), t(settings_status))

    section(t("diag.services"))
    url = settings.ai.ollama_url
    status = check_ai(url, settings.ai.chat_model)
    row(t("settings.ollama_url"), safe_url(url))
    row(t("diag.ollama"), _ai_text(tr, status))
    tesseract = find_tesseract()
    row(t("diag.tesseract"), str(tesseract) if tesseract else t("diag.tesseract_missing"))
    try:
        revision = database_revision(paths.database_file)
    except sqlite3.Error as exc:
        row(t("diag.database"), t("doctor.database_error", detail=str(exc)))
    else:
        value = t("doctor.database_absent") if revision is None else revision or "-"
        row(t("diag.database"), value)

    section(t("doctor.log_tail", count=LOG_TAIL_LINES))
    tail = log_tail(paths.log_file)
    lines.extend(f"  {line}" for line in tail or [t("doctor.no_log")])

    text = hide_home(redact("\n".join(lines))) + "\n"
    return Report(text=text, missing=missing)


def _ai_text(tr: Translator, status: AiStatus) -> str:
    text = tr.t(f"ai.badge.{status.state.value}")
    if status.state is AiState.ACTIVE:
        return f"{text} · {tr.t('ai.tooltip.active', count=len(status.models))}"
    if status.state is AiState.MODEL_MISSING:
        return f"{text} · {tr.t('ai.tooltip.model_missing', model=status.model)}"
    return text


def _stamp(now: datetime | None) -> str:
    return (now or datetime.now()).strftime("%d/%m/%Y %H:%M:%S")


def save_report(paths: AppPaths, report: Report) -> Path | None:
    """Write the report next to the data, only if the data folder already exists."""
    if not paths.data_dir.is_dir():
        return None
    target = paths.data_dir / REPORT_NAME
    target.write_text(report.text, encoding="utf-8")
    return target


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if isinstance(sys.stdout, io.TextIOWrapper):  # a console or a pipe: never a lossy code page
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # pyright: ignore[reportUnknownMemberType]
    if "--check" in args:  # used by the installer: imports only, nothing written
        missing = missing_modules()
        print("AeroStudy AI: OK" if not missing else "AeroStudy AI: " + ", ".join(missing))
        return 1 if missing else 0
    paths = AppPaths.from_environment()
    report = build_report(paths)
    print(report.text)
    try:
        saved = save_report(paths, report)
    except OSError as exc:
        print(f"!! {exc}")
        saved = None
    if saved:
        tr = Translator(read_settings(paths)[0].general.language)
        print(tr.t("doctor.saved", path=hide_home(str(saved))))
    return 1 if report.missing else 0


if __name__ == "__main__":
    sys.exit(main())
