"""Course files from Moodle, through its official mobile web service.

The user pastes their own key (Moodle: Preferences > Security keys > « Moodle mobile web
service »): AeroStudy never sees a password, and the key only gives what the Moodle app
gives. Rules kept here:
- only ``https`` sites (plain ``http`` only on this computer, for the tests);
- the key is sent only to the site the user typed: a file whose address is on another host
  is skipped, and redirects to another host are refused;
- only file types the library imports are downloaded, each with a size limit;
- names coming from Moodle are cleaned before they become file names;
- nothing about the user (name, e-mail) is stored or logged, and the key never appears in
  a log line or an error message.
"""

from __future__ import annotations

import json
import logging
import re
import shutil
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final, cast

from aerostudy.core.errors import AeroStudyError, TaskCancelledError
from aerostudy.core.tasks import TaskContext
from aerostudy.documents.checks import EXTENSIONS
from aerostudy.documents.library import FileResult, ImportReport, Library, Outcome

_log = logging.getLogger(__name__)

TIMEOUT_S: Final = 30.0
CHUNK: Final = 256 * 1024
LOCAL_HOSTS: Final = frozenset({"127.0.0.1", "localhost", "::1"})
_SAFE_URL: Final = re.compile(r"[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]+")  # RFC 3986
_UNSAFE: Final = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


class MoodleError(AeroStudyError):
    default_message_key = "moodle.error.generic"


@dataclass(frozen=True)
class Course:
    id: int
    name: str


@dataclass(frozen=True)
class CourseFile:
    course_id: int
    course: str
    section: str
    name: str  # cleaned file name
    url: str  # without the key
    size: int  # bytes
    modified: int  # Moodle time stamp (seconds)

    @property
    def key(self) -> str:
        """Identifies this version of the file for the next synchronisation."""
        return f"{self.url}#{self.modified}"


def normalise_site(site: str) -> str:
    """``https://moodle.ecole.fr`` from what the user typed; :class:`MoodleError` if unsafe."""
    text = site.strip().rstrip("/")
    if text and "://" not in text:
        text = "https://" + text
    parts = urllib.parse.urlsplit(text)
    host = (parts.hostname or "").lower()
    if not host or parts.query or parts.fragment or parts.username or parts.password:
        raise MoodleError(f"invalid site {site!r}", message_key="moodle.error.site")
    if parts.scheme != "https" and not (parts.scheme == "http" and host in LOCAL_HOSTS):
        raise MoodleError("site without https", message_key="moodle.error.https")
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def clean_name(name: str) -> str:
    """A safe Windows file name (keeps the extension)."""
    base = _UNSAFE.sub("_", Path(name.replace("\\", "/")).name).strip(" .")
    stem, dot, suffix = base.rpartition(".")
    if not dot:
        stem, suffix = base, ""
    stem = stem[:120] or "fichier"
    return f"{stem}.{suffix}" if suffix else stem


class _SameHostRedirects(urllib.request.HTTPRedirectHandler):
    def __init__(self, host: str) -> None:
        self.host = host

    def redirect_request(  # type: ignore[override]
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> urllib.request.Request | None:
        if (urllib.parse.urlsplit(newurl).hostname or "").lower() != self.host:
            fp.close()  # the refused answer is not read: free its connection
            raise MoodleError("redirect to another host refused", message_key="moodle.error.host")
        return super().redirect_request(req, fp, code, msg, headers, newurl)  # pyright: ignore[reportUnknownMemberType]


class MoodleClient:
    def __init__(self, site: str, token: str, timeout: float = TIMEOUT_S) -> None:
        self.site = normalise_site(site)
        self.host = (urllib.parse.urlsplit(self.site).hostname or "").lower()
        if not re.fullmatch(r"[A-Za-z0-9]{8,128}", token.strip()):
            raise MoodleError("malformed key", message_key="moodle.error.token")
        self._token = token.strip()
        self.timeout = timeout
        self._opener = urllib.request.build_opener(_SameHostRedirects(self.host))
        self._user_id: int | None = None

    # ------------------------------------------------------------------ web service

    def _call(self, function: str, **params: str | int) -> object:
        data = urllib.parse.urlencode(
            {"wstoken": self._token, "wsfunction": function, "moodlewsrestformat": "json", **params}
        ).encode("ascii")
        request = urllib.request.Request(
            f"{self.site}/webservice/rest/server.php",
            data=data,
            headers={"User-Agent": "AeroStudy", "Accept": "application/json"},
        )
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                payload: object = json.loads(response.read(20 * 1024 * 1024).decode("utf-8"))
        except MoodleError:
            raise
        except urllib.error.HTTPError as error:
            raise MoodleError(
                f"{function}: HTTP {error.code}", message_key="moodle.error.http", code=error.code
            ) from None
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise MoodleError(
                f"{function}: {type(error).__name__}", message_key="moodle.error.network"
            ) from None
        except (ValueError, UnicodeDecodeError):
            raise MoodleError(f"{function}: not JSON", message_key="moodle.error.answer") from None
        except Exception as error:  # noqa: BLE001 - never let a message quote the request
            raise MoodleError(
                f"{function}: {type(error).__name__}", message_key="moodle.error.network"
            ) from None
        error_info = _as_dict(payload)
        if error_info is not None and "exception" in error_info:
            code = str(error_info.get("errorcode", ""))
            _log.warning("Moodle refused %s (%s)", function, code)
            if code in {"invalidtoken", "accessexception"}:
                raise MoodleError(code, message_key="moodle.error.token")
            if code == "servicenotavailable" or code == "enablewsdescription":
                raise MoodleError(code, message_key="moodle.error.service")
            raise MoodleError(code, message_key="moodle.error.refused", code=code[:60])
        return payload

    def user_id(self) -> int:
        """Checks the key (``core_webservice_get_site_info``)."""
        if self._user_id is None:
            info = _as_dict(self._call("core_webservice_get_site_info")) or {}
            user = info.get("userid")
            if not isinstance(user, int) or isinstance(user, bool):
                raise MoodleError("no user id", message_key="moodle.error.answer")
            self._user_id = user
        return self._user_id

    def courses(self) -> list[Course]:
        rows = self._call("core_enrol_get_users_courses", userid=self.user_id())
        if not _is_list(rows):
            raise MoodleError("courses: not a list", message_key="moodle.error.answer")
        found: list[Course] = []
        for row in _dicts(rows):
            course_id = _int(row.get("id"))
            if course_id:
                name = str(row.get("fullname") or row.get("shortname") or course_id)
                found.append(Course(course_id, _text(name)))
        return sorted(found, key=lambda c: c.name.lower())

    def files(self, course: Course) -> tuple[list[CourseFile], int]:
        """The course's files the library can import, and how many others were skipped."""
        sections = self._call("core_course_get_contents", courseid=course.id)
        if not _is_list(sections):
            raise MoodleError("contents: not a list", message_key="moodle.error.answer")
        found: list[CourseFile] = []
        skipped = 0
        for section in _dicts(sections):
            section_name = _text(str(section.get("name") or ""))
            for module in _dicts(section.get("modules")):
                for item in _dicts(module.get("contents")):
                    if item.get("type") != "file":
                        continue
                    name = clean_name(str(item.get("filename") or ""))
                    url = str(item.get("fileurl") or "")
                    if Path(name).suffix.lower() not in EXTENSIONS or not self._own_url(url):
                        skipped += 1
                        continue
                    found.append(
                        CourseFile(
                            course.id,
                            course.name,
                            section_name,
                            name,
                            _without_token(url),
                            _int(item.get("filesize")),
                            _int(item.get("timemodified")),
                        )
                    )
        return found, skipped

    # ------------------------------------------------------------------ downloads

    def _own_url(self, url: str) -> bool:
        if not _SAFE_URL.fullmatch(url):  # spaces, control or odd characters: never used
            _log.warning("Moodle file with a malformed address skipped")
            return False
        parts = urllib.parse.urlsplit(url)
        same = (parts.hostname or "").lower() == self.host
        if not same:
            _log.warning("Moodle file on another host skipped (the key is never sent there)")
        return same and parts.scheme == urllib.parse.urlsplit(self.site).scheme

    def download(
        self,
        file: CourseFile,
        folder: Path,
        max_bytes: int,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> Path:
        """Save ``file`` in ``folder`` (a fresh name if taken). Stops past ``max_bytes``."""
        if not self._own_url(file.url):
            raise MoodleError("file on another host", message_key="moodle.error.host")
        if file.size > max_bytes:
            raise MoodleError(
                "file too large", message_key="moodle.error.too_large", name=file.name
            )
        separator = "&" if "?" in file.url else "?"
        url = f"{file.url}{separator}{urllib.parse.urlencode({'token': self._token})}"
        target = _free_path(folder / file.name)
        partial = target.with_name(target.name + ".part")
        written = 0
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "AeroStudy"})
            with (
                self._opener.open(request, timeout=self.timeout) as response,
                partial.open("wb") as out,
            ):
                if "application/json" in (response.headers.get("Content-Type") or ""):
                    raise MoodleError("error instead of file", message_key="moodle.error.token")
                while chunk := response.read(CHUNK):
                    if cancelled():
                        raise MoodleError("cancelled", message_key="moodle.error.cancelled")
                    written += len(chunk)
                    if written > max_bytes:
                        raise MoodleError(
                            "file too large", message_key="moodle.error.too_large", name=file.name
                        )
                    out.write(chunk)
            partial.replace(target)
            return target
        except urllib.error.HTTPError as error:
            raise MoodleError(
                f"download: HTTP {error.code}", message_key="moodle.error.http", code=error.code
            ) from None
        except MoodleError:
            raise
        except Exception as error:  # noqa: BLE001 - any other error may quote the URL (key)
            raise MoodleError(
                f"download: {type(error).__name__}", message_key="moodle.error.network"
            ) from None
        finally:
            partial.unlink(missing_ok=True)


def _is_list(value: object) -> bool:
    return isinstance(value, list)


def _as_dict(value: object) -> dict[str, Any] | None:
    return cast("dict[str, Any]", value) if isinstance(value, dict) else None


def _dicts(value: object) -> Iterable[dict[str, Any]]:
    if isinstance(value, list):
        for item in cast("list[object]", value):
            row = _as_dict(item)
            if row is not None:
                yield row


def _int(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


def _text(value: str) -> str:
    """Moodle names may hold HTML entities and tags: plain text, one line, bounded."""
    import html

    plain = re.sub(r"<[^>]*>", "", html.unescape(value))
    return " ".join(plain.split())[:200]


def _without_token(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    query = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query) if k != "token"]
    return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(query)))


def _free_path(path: Path) -> Path:
    candidate, number = path, 2
    while candidate.exists() or candidate.with_name(candidate.name + ".part").exists():
        candidate = path.with_name(f"{path.stem} ({number}){path.suffix}")
        number += 1
    return candidate


# ---------------------------------------------------------------------- synchronisation


@dataclass
class MoodleState:
    """What is remembered between two synchronisations (``moodle.json``, no secret).

    ``files`` holds :attr:`CourseFile.key` of every file already brought in, so a new
    synchronisation downloads only what was added or changed on Moodle.
    """

    site: str = ""
    courses: list[int] = field(default_factory=list[int])
    files: set[str] = field(default_factory=set[str])

    @classmethod
    def load(cls, path: Path) -> MoodleState:
        try:
            raw = _as_dict(json.loads(path.read_text(encoding="utf-8"))) or {}
        except FileNotFoundError:
            return cls()
        except (OSError, ValueError) as error:
            _log.warning("Moodle state unreadable (%s): starting again", type(error).__name__)
            return cls()
        courses = [c for c in _list(raw.get("courses")) if isinstance(c, int)]
        files = {f for f in _list(raw.get("files")) if isinstance(f, str)}
        return cls(str(raw.get("site") or ""), courses, files)

    def save(self, path: Path) -> None:
        data = {
            "version": 1,
            "site": self.site,
            "courses": self.courses,
            "files": sorted(self.files),
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        temporary.replace(path)


KEPT: Final = frozenset(
    {Outcome.IMPORTED, Outcome.NEW_VERSION, Outcome.DUPLICATE, Outcome.REJECTED}
)  # a failure is tried again next time


def synchronise(
    client: MoodleClient,
    courses: Iterable[Course],
    library: Library,
    state: MoodleState,
    state_file: Path,
    workdir: Path,
    max_bytes: int,
    report: ImportReport,
    ctx: TaskContext | None = None,
) -> ImportReport:
    """Download the new or changed files of ``courses`` and import them in ``library``.

    The report fills up as it goes (the library screen shows it like a folder import).
    Downloads are temporary: the library keeps its own copy, ``workdir`` is emptied.
    """
    cancelled = (lambda: ctx.cancelled) if ctx is not None else (lambda: False)
    if ctx is not None:
        ctx.report(None, "")
    wanted: list[CourseFile] = []
    for course in courses:
        if ctx is not None:
            ctx.check_cancelled()
        files, skipped = client.files(course)
        if skipped:
            _log.info("Moodle course %d: %d item(s) not importable skipped", course.id, skipped)
        wanted.extend(f for f in files if f.key not in state.files)
    report.total = len(wanted)
    _log.info("Moodle: %d new or changed file(s) to bring in", len(wanted))
    try:
        for index, file in enumerate(wanted):
            if ctx is not None:
                ctx.check_cancelled()
                ctx.report(index / max(1, len(wanted)), file.name)
            folder = workdir / clean_name(file.course or str(file.course_id))
            folder.mkdir(parents=True, exist_ok=True)
            try:
                path = client.download(file, folder, max_bytes, cancelled)
            except MoodleError as error:
                if error.message_key == "moodle.error.cancelled":
                    raise TaskCancelledError("Moodle download cancelled") from None
                report.results.append(
                    FileResult(
                        Path(file.name),
                        Outcome.FAILED,
                        None,
                        error.message_key,
                        {"name": file.name, **error.params},
                    )
                )
                continue
            try:
                result = library.import_one(path, cancelled)
            finally:
                path.unlink(missing_ok=True)
            report.results.append(result)
            if result.outcome in KEPT:
                state.files.add(file.key)
                state.save(state_file)
    except TaskCancelledError:
        report.cancelled = True
        raise
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    if ctx is not None:
        ctx.report(1.0, "")
    return report


def _list(value: object) -> list[object]:
    return cast("list[object]", value) if isinstance(value, list) else []
