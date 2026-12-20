"""Formulas drawn by KaTeX in a locked web view (T-061)."""

from __future__ import annotations

from typing import cast

import pytest
from pytestqt.qtbot import QtBot

from aerostudy.ui import math_view
from aerostudy.ui.math_view import (
    KATEX_DIR,
    MathViewLike,
    answer_html,
    has_math,
    make_math_view,
    math_available,
)
from aerostudy.ui.theme import DARK, LIGHT


def test_katex_files_are_shipped() -> None:
    for name in ("katex.min.js", "katex.min.css", "contrib/auto-render.min.js"):
        assert (KATEX_DIR / name).is_file(), name
    assert list((KATEX_DIR / "fonts").glob("*.woff2"))
    assert "MIT" in (KATEX_DIR / "LICENSE-KaTeX-MIT.txt").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "text",
    [
        r"Le moment $M = F d$.",
        r"$$\sum_{i=1}^n \varepsilon_i$$",
        r"Soit \(x^2\) et \[\int_0^1 f\].",
    ],
)
def test_formulas_are_found(text: str) -> None:
    assert has_math(text)


@pytest.mark.parametrize("text", ["Ça coûte 5 $ et 6 $.", "Pas de formule ici.", "prix: 5$"])
def test_dollars_alone_are_not_formulas(text: str) -> None:
    assert not has_math(text)


def test_formula_sources_are_kept_escaped() -> None:
    page = answer_html(r"Avec $a < b$ et $$\frac{1}{2}$$ [1].", LIGHT)
    assert '<span class="math">a &lt; b</span>' in page
    assert '<span class="math display">\\frac{1}{2}</span>' in page
    assert "[1]" in page


def test_model_text_cannot_add_html() -> None:
    hostile = (
        'Voir <img src="http://evil.example/x.png"> et <script>alert(1)</script> '
        "![image](http://evil.example/y.png) $x</span><script>alert(2)</script>$"
    )
    page = answer_html(hostile, DARK)
    body = page[page.index('<div id="answer">') :]
    assert "<script>" not in body and "<img" not in body
    assert "&lt;script&gt;" in body  # shown as text
    assert "evil.example/y.png" not in body  # Markdown picture dropped


def test_page_is_locked_down() -> None:
    page = answer_html("$x$", DARK)
    assert "default-src 'none'" in page
    assert "connect-src 'none'" in page and "img-src 'none'" in page
    assert DARK.text_primary in page


def test_huge_formula_stays_text() -> None:
    text = "$" + "x+" * 1500 + "x$"
    assert '<span class="math' not in answer_html(text, DARK)


def test_view_draws_formulas(qtbot: QtBot) -> None:
    if not math_available():
        pytest.skip("QtWebEngine not installed")
    widget = make_math_view()
    qtbot.addWidget(widget)
    widget.resize(600, 100)
    widget.show()
    view = cast("MathViewLike", widget)
    view.show_answer(r"Somme : $$\sum_{i=1}^{n} \varepsilon_i$$ [1]", DARK)
    qtbot.waitUntil(lambda: view.rendered, timeout=20000)
    page = widget.page()  # pyright: ignore[reportAttributeAccessIssue, reportUnknownMemberType, reportUnknownVariableType]
    result: list[object] = []
    page.runJavaScript(  # pyright: ignore[reportUnknownMemberType]
        "document.querySelectorAll('.katex').length", 0, result.append
    )
    qtbot.waitUntil(lambda: bool(result), timeout=10000)
    assert result == [1]
    assert view.toPlainText().startswith("Somme")


def test_unavailable_engine_means_text(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(math_view, "_available", False)
    assert not math_available()


def test_marker_like_text_is_harmless() -> None:
    page = answer_html("KTXMATH99KTX KTX0N0KTX $x$", DARK)
    assert "KTXMATH99KTX" in page and "KTX0N0KTX" in page
    assert '<span class="math">x</span>' in page


def test_solver_claims_use_entire_formulas() -> None:
    from aerostudy.ui.math_view import calculation_candidates

    text = r"Exemple $2+2=4$ et \(\frac{3}{2}=1,5\)."
    assert calculation_candidates(text) == ["2+2=4", r"\frac{3}{2}=1,5"]
    assert calculation_candidates("Bilan [1].\n4 + 4 = 7 [1]") == ["4 + 4 = 7"]
    assert calculation_candidates("1 + 1 = 2 $+ 3$") == []
    assert calculation_candidates("Projet 2026 [2]") == []
    assert calculation_candidates("0" * 32001 + "+1=1") == []
