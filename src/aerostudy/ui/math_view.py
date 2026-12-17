"""Answers with formulas, drawn by KaTeX in a locked web view (T-061, ADR-027).

The answer is untrusted text (it comes from a model that read the courses). So the view:
- receives HTML built here: Markdown without any HTML of its own, formulas escaped;
- loads nothing but the KaTeX files shipped with the application (a request interceptor
  refuses everything else, and a Content-Security-Policy forbids images, frames and
  connections);
- follows no link and opens no window;
- runs KaTeX with ``trust: false`` (no ``\\href``, ``\\url``, ``\\includegraphics``).

QtWebEngine is heavy: it is imported only when the first formula is shown.
"""

from __future__ import annotations

import html
import logging
import re
import secrets
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, Protocol

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QResizeEvent, QTextDocument

from aerostudy.ui.theme import ASSETS, Tokens

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget

_log = logging.getLogger(__name__)

KATEX_DIR: Final = Path(str(ASSETS / "katex"))
# $$…$$, \[…\], \(…\) and $…$ (not « 5 $ » : a $ followed by a space does not open a formula).
_MATH: Final = re.compile(
    r"\$\$(.+?)\$\$|\\\[(.+?)\\\]|\\\((.+?)\\\)|(?<![\\\w$])\$(?=\S)(.+?)(?<=\S)\$(?!\w)",
    re.DOTALL,
)
MAX_FORMULA: Final = 2000  # characters; longer ones stay as text
FONT_SETTLE_MS: Final = (150, 600, 1500)  # height measured again once the fonts are in


def has_math(text: str) -> bool:
    return _MATH.search(text) is not None


def _formula(match: re.Match[str]) -> tuple[str, bool]:
    display = match.group(1) is not None or match.group(2) is not None
    body = next(g for g in match.groups() if g is not None)
    return body.strip(), display


def calculation_candidates(markdown: str) -> list[str]:
    """Keep complete formula spans or arithmetic lines. Never verify a numeric substring."""
    if len(markdown) > 32000:
        return []
    found: list[str] = []

    def keep(text: str) -> None:
        if (
            len(found) >= 20
            or not re.search(r"[0-9]", text)
            or re.fullmatch(r"[+-]\s*\d+(?:[.,]\d+)?", text)
        ):
            return
        if re.search(r"[=+*/^²³÷·\u00d7]|[0-9)]\s*[-\u2212]|sqrt|frac", text) and text not in found:
            found.append(text)

    def plain(block: str) -> None:
        for line in block.splitlines():
            if len(found) >= 20:
                return
            line = re.sub(r"(?:\s*\[\d+\])+\s*$", "", line.strip()).strip()
            if re.match(r"^[^\d=+*/^:]+:", line):
                line = line.partition(":")[2].strip()
            line = line.removesuffix(".").strip()
            if len(line) > 2 and line.startswith("\x60") and line.endswith("\x60"):
                line = line[1:-1]
            if re.match(r"^(?:[0-9(+\u2212-]|sqrt)", line):
                keep(line)

    end = 0
    for match in _MATH.finditer(markdown):
        # Skip any plain line containing inline math rather than splitting a claim.
        start = markdown.rfind("\n", 0, match.start()) + 1
        if start > end:
            plain(markdown[end:start])
        keep(_formula(match)[0])
        newline = markdown.find("\n", match.end())
        end = len(markdown) if newline < 0 else newline + 1
        if len(found) >= 20:
            break
    plain(markdown[end:])
    return found


def answer_html(markdown: str, tokens: Tokens) -> str:
    """The page shown for ``markdown``: text as Markdown (no HTML), formulas kept for KaTeX."""
    formulas: list[tuple[str, bool]] = []
    # A fresh random marker per answer: the model's text cannot guess it (no collision).
    nonce = secrets.token_hex(8)

    def keep(match: re.Match[str]) -> str:
        formula = _formula(match)
        if len(formula[0]) > MAX_FORMULA:
            return match.group(0)
        formulas.append(formula)
        return f"KTX{nonce}N{len(formulas) - 1}KTX"

    protected = _MATH.sub(keep, markdown)
    document = QTextDocument()
    features = QTextDocument.MarkdownFeature
    document.setMarkdown(protected, features.MarkdownDialectGitHub | features.MarkdownNoHTML)
    body = document.toHtml()
    body = body[body.find("<body") :]
    body = body[body.find(">") + 1 : body.rfind("</body>")]
    body = re.sub(r"<img\b[^>]*>", "", body)  # Markdown pictures: never loaded

    def put_back(match: re.Match[str]) -> str:
        index = int(match.group(1))
        if index >= len(formulas):  # cannot happen with a fresh marker; never fail on it
            return match.group(0)
        source, display = formulas[index]
        cls = "math display" if display else "math"
        return f'<span class="{cls}">{html.escape(source)}</span>'

    body = re.sub(rf"KTX{nonce}N(\d+)KTX", put_back, body)
    t = tokens
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src file:;
 style-src file: 'unsafe-inline'; font-src file:; img-src 'none'; connect-src 'none';
 frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'">
<link rel="stylesheet" href="katex.min.css">
<script src="katex.min.js"></script>
<script src="contrib/auto-render.min.js"></script>
<style>
html, body {{ margin: 0; padding: 0; background: transparent; color: {t.text_primary};
  font-family: "Inter", "Segoe UI", sans-serif; font-size: 14px; line-height: 1.45;
  overflow: hidden; }}
#answer {{ display: flow-root; }}
p {{ margin: 0 0 8px 0; }}
a {{ color: {t.text_primary}; text-decoration: none; pointer-events: none; }}
.katex-display {{ margin: 6px 0; overflow-x: auto; overflow-y: hidden; }}
.math-error {{ color: {t.warning}; font-family: monospace; }}
</style></head>
<body><div id="answer">{body}</div></body></html>"""


# Run by the application, not by the page: the CSP forbids inline scripts.
RENDER_JS: Final = """
(function () {
  var nodes = document.querySelectorAll('span.math');
  for (var i = 0; i < nodes.length; i++) {
    var node = nodes[i];
    var source = node.textContent;
    try {
      katex.render(source, node, {displayMode: node.classList.contains('display'),
        throwOnError: false, trust: false, strict: 'ignore', maxSize: 20, maxExpand: 300});
    } catch (e) {
      node.className = 'math-error';
      node.textContent = source;
    }
  }
})();
"""
HEIGHT_JS: Final = "Math.ceil(document.getElementById('answer').getBoundingClientRect().height)"

_profile: Any = None  # one off-the-record profile for every view, created on first use


def _locked_profile() -> Any:
    """An in-memory profile whose requests can only reach the KaTeX files."""
    global _profile
    if _profile is not None:
        return _profile
    from PySide6.QtWebEngineCore import (
        QWebEngineProfile,
        QWebEngineUrlRequestInfo,
        QWebEngineUrlRequestInterceptor,
    )

    allowed = KATEX_DIR.resolve()

    class OnlyKatex(QWebEngineUrlRequestInterceptor):
        def interceptRequest(self, info: QWebEngineUrlRequestInfo) -> None:  # noqa: N802
            url = info.requestUrl()
            main_frame = QWebEngineUrlRequestInfo.ResourceType.ResourceTypeMainFrame
            if url.scheme() == "data" and info.resourceType() == main_frame:
                return  # the page given by setHtml
            if url.isLocalFile():
                try:
                    Path(url.toLocalFile()).resolve().relative_to(allowed)
                    return
                except ValueError:
                    pass
            _log.info("Formula view: request refused (%s)", url.scheme())
            info.block(True)

    profile = QWebEngineProfile()  # no storage name: off the record, nothing on disk
    profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
    profile.setPersistentCookiesPolicy(
        QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies
    )
    interceptor = OnlyKatex(profile)
    profile.setUrlRequestInterceptor(interceptor)
    profile.setProperty("aerostudy_interceptor", interceptor)  # kept alive with the profile
    _profile = profile
    return profile


_available: bool | None = None


def math_available() -> bool:
    """Whether formulas can be drawn (QtWebEngine importable, KaTeX files present)."""
    global _available
    if _available is None:
        try:
            import PySide6.QtWebEngineWidgets  # noqa: F401  # pyright: ignore[reportUnusedImport]

            _available = (KATEX_DIR / "katex.min.js").is_file()
        except ImportError as error:
            _log.warning("Formulas shown as text: QtWebEngine unavailable (%s)", error)
            _available = False
    return _available


def make_math_view(parent: QWidget | None = None) -> QWidget:
    """A view that shows one answer with its formulas, as tall as its content."""
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView

    class LockedPage(QWebEnginePage):
        # Qt's own parameter names are kept (N803) so the overrides match the base class.
        # New windows: the base class already refuses them (createWindow returns none).
        def acceptNavigationRequest(  # noqa: N802
            self,
            url: QUrl | str,
            type: QWebEnginePage.NavigationType,
            isMainFrame: bool,  # noqa: N803
        ) -> bool:
            # Only the page set by the application; every link click is refused.
            return type == QWebEnginePage.NavigationType.NavigationTypeTyped

        def javaScriptConsoleMessage(  # noqa: N802
            self,
            level: QWebEnginePage.JavaScriptConsoleMessageLevel,
            message: str,
            lineNumber: int,  # noqa: N803
            sourceID: str,  # noqa: N803
        ) -> None:
            _log.debug("Formula view console: %s", message[:200])

    class MathView(QWebEngineView):
        def __init__(self) -> None:
            super().__init__(parent)
            self.setObjectName("MathView")
            page = LockedPage(_locked_profile(), self)
            settings = page.settings()
            attribute = QWebEngineSettings.WebAttribute
            for name, on in (
                (attribute.JavascriptEnabled, True),  # KaTeX
                (attribute.JavascriptCanOpenWindows, False),
                (attribute.JavascriptCanAccessClipboard, False),
                (attribute.LocalContentCanAccessRemoteUrls, False),
                (attribute.LocalContentCanAccessFileUrls, True),  # the KaTeX files
                (attribute.PluginsEnabled, False),
                (attribute.AutoLoadImages, False),
                (attribute.PdfViewerEnabled, False),
                (attribute.NavigateOnDropEnabled, False),
            ):
                settings.setAttribute(name, on)
            page.setBackgroundColor(QColor(Qt.GlobalColor.transparent))
            self.setPage(page)
            self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
            self.setAcceptDrops(False)
            self.setMinimumHeight(24)
            self.source_text = ""
            self.rendered = False
            page.loadFinished.connect(self._render)

        def show_answer(self, markdown: str, tokens: Tokens) -> None:
            self.source_text = markdown
            self.rendered = False
            base = QUrl.fromLocalFile(str(KATEX_DIR) + "/")
            self.setHtml(answer_html(markdown, tokens), base)

        def toPlainText(self) -> str:  # noqa: N802 - same reading as the text view
            return self.source_text

        def _render(self, ok: bool) -> None:
            if ok:
                self.page().runJavaScript(RENDER_JS + HEIGHT_JS, 0, self._fit)

        def _fit(self, height: object) -> None:
            first = not self.rendered
            self.rendered = True
            if isinstance(height, int | float) and height > 0:
                self.setFixedHeight(int(height) + 4)
            if first:  # the KaTeX fonts arrive a little later and change the height
                for delay in FONT_SETTLE_MS:
                    QTimer.singleShot(delay, self, self._measure)

        def _measure(self) -> None:
            self.page().runJavaScript(HEIGHT_JS, 0, self._fit)

        def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
            super().resizeEvent(event)
            if self.rendered and event.size().width() != event.oldSize().width():
                self._measure()

    return MathView()


class MathViewLike(Protocol):
    """What the screens use of a formula view."""

    rendered: bool

    def show_answer(self, markdown: str, tokens: Tokens) -> None: ...
    def toPlainText(self) -> str: ...  # noqa: N802
