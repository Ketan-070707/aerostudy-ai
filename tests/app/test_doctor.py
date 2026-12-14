import json
from datetime import datetime
from pathlib import Path

import pytest

from aerostudy.ai.status import AiState, AiStatus
from aerostudy.app import bootstrap, doctor, wipe
from aerostudy.core.paths import AppPaths
from aerostudy.database import migrate

NOW = datetime(2026, 12, 14, 9, 30)


def offline(_url: str, _model: str) -> AiStatus:
    return AiStatus(AiState.UNAVAILABLE)


def test_report_before_first_start(tmp_path: Path) -> None:
    paths = AppPaths(tmp_path / "never started")
    report = doctor.build_report(paths, check_ai=offline, now=NOW)
    assert report.missing == []
    assert "14/12/2026 09:30:00" in report.text
    assert "pas encore créé (l'application n'a jamais été lancée)" in report.text
    assert "aucun journal pour l'instant" in report.text
    assert not paths.data_dir.exists()  # the report itself creates nothing
    assert doctor.save_report(paths, report) is None


def test_report_after_start_is_shareable(isolated_data_dir: Path) -> None:
    services = bootstrap.start()
    services.config.save(services.config.settings)
    services.shutdown()
    paths = AppPaths(isolated_data_dir)
    with paths.log_file.open("a", encoding="utf-8") as log:
        log.write("request with api_key=sk-abcdefghijklmnop failed\n")
    settings = json.loads(paths.config_file.read_text(encoding="utf-8"))
    settings["ai"]["ollama_url"] = "http://me:hunter2@box:11434/?token=abc"
    paths.config_file.write_text(json.dumps(settings), encoding="utf-8")

    report = doctor.build_report(paths, check_ai=offline, now=NOW)

    assert f"Base de données : {migrate.head_revision()}" in report.text  # read-only revision
    assert "http://box:11434/" in report.text
    for secret in ("hunter2", "token=abc", "sk-abcdefghijklmnop"):
        assert secret not in report.text
    assert str(Path.home()) not in report.text and "%USERPROFILE%" in report.text
    saved = doctor.save_report(paths, report)
    assert saved == isolated_data_dir / "diagnostic.txt"
    assert saved.read_text(encoding="utf-8") == report.text  # pyright: ignore[reportOptionalMemberAccess]


def test_broken_settings_are_reported_not_touched(isolated_data_dir: Path) -> None:
    paths = AppPaths(isolated_data_dir)
    paths.config_file.write_text("{not json", encoding="utf-8")
    report = doctor.build_report(paths, check_ai=offline, now=NOW)
    assert "illisibles" in report.text
    assert sorted(p.name for p in isolated_data_dir.iterdir()) == [paths.config_file.name]


def test_english_report(isolated_data_dir: Path) -> None:
    paths = AppPaths(isolated_data_dir)
    paths.config_file.write_text(json.dumps({"general": {"language": "en"}}), encoding="utf-8")
    report = doctor.build_report(paths, check_ai=offline, now=NOW)
    assert report.text.startswith("AeroStudy AI — diagnostics report")
    assert "Free disk space: " in report.text


def test_check_mode_reports_missing_modules(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert doctor.main(["--check"]) == 0
    assert capsys.readouterr().out.strip() == "AeroStudy AI: OK"
    monkeypatch.setattr(doctor, "REQUIRED_MODULES", ("sqlalchemy", "no_such_module_x"))
    assert doctor.main(["--check"]) == 1
    assert "no_such_module_x" in capsys.readouterr().out


def test_wipe_deletes_an_aerostudy_folder(isolated_data_dir: Path) -> None:
    bootstrap.start().shutdown()
    assert wipe.main() == 0
    assert not isolated_data_dir.exists()


def test_wipe_refuses_a_foreign_folder(
    isolated_data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (isolated_data_dir / "my-thesis.docx").write_text("x", encoding="utf-8")
    assert wipe.main() == 1
    assert (isolated_data_dir / "my-thesis.docx").exists()
    assert "Suppression refusée" in capsys.readouterr().out
