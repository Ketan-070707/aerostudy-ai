from pathlib import Path

import pytest
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot

from aerostudy.ui.science import ExpressionInput, SciencePlot
from tests.ui.conftest import Ui


def test_preview_fallback(ui: Ui, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("aerostudy.ui.science.math_available", lambda: False)
    editor = ExpressionInput(ui.ctx.theme, ui.ctx.t)
    qtbot.addWidget(editor)
    QTest.keyClicks(editor.field, "x^2")
    qtbot.waitUntil(lambda: editor.preview_text() == "x^2")
    editor.field.clear()
    qtbot.waitUntil(lambda: not editor.preview_text())


def test_plot_exports(ui: Ui, qtbot: QtBot, tmp_path: Path) -> None:
    plot = SciencePlot(ui.ctx.theme, "t (s)", "v (m/s)")
    qtbot.addWidget(plot)
    plot.show()
    plot.set_series([0, 1], [0, 2])
    ui.ctx.theme.apply("light")
    plot.export_csv(tmp_path / "v.csv")
    assert (tmp_path / "v.csv").read_text(encoding="utf-8").splitlines() == [
        "t (s),v (m/s)",
        "0,0",
        "1,2",
    ]
    plot.export_png(tmp_path / "v.png")
    assert (tmp_path / "v.png").read_bytes().startswith(b"\x89PNG")
    for x, y in [([], []), ([1], [1, 2]), ([0, 1], [0, float("nan")])]:
        with pytest.raises(ValueError):
            plot.set_series(x, y)


def test_gallery_rejects_bad_speed_and_recovers(
    ui: Ui, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    from aerostudy.ui.science_gallery import ScienceGallery

    monkeypatch.setattr("aerostudy.ui.science.math_available", lambda: False)
    gallery = ScienceGallery(ui.ctx.theme, ui.services.translator)
    qtbot.addWidget(gallery)
    gallery.show()
    assert gallery.plot.rows[-1][1] == pytest.approx(65 * 1000 / 60)
    for invalid in ("1 kg", "-5 m/s", "10001 m/s"):
        gallery.field.setText(invalid)
        assert not gallery.png.isEnabled() and not gallery.csv.isEnabled()
        assert gallery.plot.isHidden()
    gallery.field.setText("36 km/h")
    assert gallery.csv.isEnabled() and not gallery.plot.isHidden()
    assert gallery.plot.rows[-1] == (60, 600)
    gallery.reset.click()
