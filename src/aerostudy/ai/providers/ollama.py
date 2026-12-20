# Adapted from noor-local (noor/core/local.py), MIT, same author: model list, download,
# unloading, streaming that stops at once, hidden reasoning. Rewritten with the standard
# library, typed, and following the cohabitation rules of ADR-008.
"""The local Ollama as a :class:`~aerostudy.ai.providers.base.Provider`.

Only a local Ollama is accepted: the questions and, later, the passages of the student's
courses never leave the computer (CLAUDE.md rule 4).

Cohabitation with Noor (ADR-008), checked with ``/api/ps`` before every answer:

1. a model AeroStudy did not load itself is never unloaded by AeroStudy;
2. the ``keep_alive`` sent is never shorter than the one in place;
3. one chat model at a time: switching models unloads the previous one if AeroStudy loaded it;
   :meth:`OllamaProvider.release` frees what AeroStudy loaded, on demand and when closing.
"""

from __future__ import annotations

import contextlib
import http.client
import json
import logging
import re
import socket
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from datetime import UTC, datetime
from typing import Final, cast
from urllib.parse import urlsplit

from aerostudy.ai.embeddings import OllamaEmbedder
from aerostudy.ai.local import is_local_url
from aerostudy.ai.providers.base import (
    Cancellation,
    ChatMessage,
    ChatOptions,
    ChatResult,
    LoadedModel,
    ModelInfo,
    ProviderError,
    PullProgress,
    Usage,
)
from aerostudy.core.config import AiSettings
from aerostudy.core.errors import TaskCancelledError

_log = logging.getLogger(__name__)

QUICK_TIMEOUT_S: Final = 5.0  # lists, unloading
ANSWER_TIMEOUT_S: Final = 600.0  # longest silence while answering (loading a model included)
PULL_TIMEOUT_S: Final = 120.0  # longest silence while downloading
KEEP_ALIVE_OURS: Final = "30m"  # if AeroStudy stops abruptly, the memory comes back by itself
KEEP_ALIVE_OURS_S: Final = 30 * 60
FOREVER_YEAR: Final = 2200  # Ollama reports « kept until unloaded » as a date centuries ahead
MODEL_NAME: Final = re.compile(r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9._-]+)?(:[A-Za-z0-9._-]+)?$")
MAX_MODEL_NAME: Final = 100


def chat_options(ai: AiSettings) -> ChatOptions:
    """Options of the settings (the same as Noor's by default, so Ollama never reloads)."""
    return ChatOptions(num_ctx=ai.num_ctx, num_thread=ai.num_thread, think=ai.think)


def valid_model_name(name: str) -> bool:
    return len(name) <= MAX_MODEL_NAME and MODEL_NAME.match(name) is not None


def same_model(a: str, b: str) -> bool:
    """« qwen3 » and « qwen3:latest » are the same model for Ollama."""

    def full(name: str) -> str:
        return name if ":" in name else f"{name}:latest"

    return full(a) == full(b)


# ----------------------------------------------------------------- hidden reasoning

_THINK = re.compile(r"<think>.*?(?:</think>|$)", re.S)
_OPEN = "<think>"


def visible_text(raw: str) -> str:
    """The answer without the reasoning (``<think>…</think>``) some models write in it."""
    text = raw
    if "</think>" in text and _OPEN not in text.split("</think>", 1)[0]:
        text = text.split("</think>", 1)[1]  # opening tag added by the chat template
    text = _THINK.sub("", text)
    for size in range(len(_OPEN) - 1, 0, -1):  # a tag still arriving
        if text.endswith(_OPEN[:size]):
            text = text[:-size]
            break
    return text.lstrip()


def parse_expiry(value: object) -> datetime | None:
    """``expires_at`` of ``/api/ps``. ``None`` means kept until unloaded (or unknown)."""
    if not isinstance(value, str) or not value:
        return None
    # Ollama writes nanoseconds; Python reads at most microseconds.
    text = re.sub(r"(\.\d{6})\d+", r"\1", value.replace("Z", "+00:00"))
    try:
        when = datetime.fromisoformat(text)
    except ValueError:
        _log.debug("Unreadable expiry from Ollama: %s", value)
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return None if when.year >= FOREVER_YEAR else when


def keep_alive_for(loaded: LoadedModel | None, ours: bool, now: datetime) -> str | int:
    """ADR-008 rule 2: never shorter than what is in place for a model someone else loaded."""
    if loaded is None or ours:
        return KEEP_ALIVE_OURS
    if loaded.expires_at is None:
        return -1  # kept until unloaded (Noor)
    remaining = int((loaded.expires_at - now).total_seconds()) + 1
    return max(remaining, KEEP_ALIVE_OURS_S)


def _seconds(value: object) -> float:
    """Ollama durations are in nanoseconds."""
    return float(value) / 1e9 if isinstance(value, int | float) else 0.0


def _int(value: object) -> int:
    return int(value) if isinstance(value, int | float) else 0


def _abort(connection: http.client.HTTPConnection) -> None:
    """Stop a connection from another thread: a blocked read returns at once."""
    sock = connection.sock
    if sock is not None:
        with contextlib.suppress(OSError):  # already closed
            sock.shutdown(socket.SHUT_RDWR)
    connection.close()


class OllamaProvider:
    def __init__(self, base_url: Callable[[], str]) -> None:
        self._base_url = base_url  # read at every call: the settings may change
        self._lock = threading.Lock()
        self._ours: set[str] = set()  # models AeroStudy loaded itself
        self._chat_model = ""
        self._thinking: dict[str, bool] = {}
        self._active: set[Cancellation] = set()

    @property
    def name(self) -> str:
        return "ollama"

    @property
    def ours(self) -> frozenset[str]:
        with self._lock:
            return frozenset(self._ours)

    # ----------------------------------------------------------------- connection

    def _connection(
        self, timeout: float, endpoint: str | None = None
    ) -> http.client.HTTPConnection:
        url = self._base_url() if endpoint is None else endpoint
        if not is_local_url(url):
            raise ProviderError(f"Ollama URL is not local: {url}", message_key="ai.error.not_local")
        parts = urlsplit(url)
        host = parts.hostname or "127.0.0.1"
        if parts.scheme == "https":
            return http.client.HTTPSConnection(host, parts.port or 443, timeout=timeout)
        if parts.scheme != "http":
            raise ProviderError(f"bad Ollama URL: {url}", message_key="ai.error.not_local")
        return http.client.HTTPConnection(host, parts.port or 80, timeout=timeout)

    def _call(
        self, method: str, path: str, body: object = None, *, endpoint: str | None = None
    ) -> object:
        """A short request; its JSON answer."""
        connection = self._connection(QUICK_TIMEOUT_S, endpoint)
        try:
            data = None if body is None else json.dumps(body).encode("utf-8")
            headers = {"Content-Type": "application/json"} if data is not None else {}
            connection.request(method, path, body=data, headers=headers)
            response = connection.getresponse()
            raw = response.read()
            if response.status >= 400:
                raise _http_error(response.status, raw)
            return json.loads(raw.decode("utf-8")) if raw else {}
        except (OSError, http.client.HTTPException, ValueError) as exc:
            raise ProviderError(
                f"Ollama not reachable: {exc}", message_key="ai.error.unavailable"
            ) from exc
        finally:
            connection.close()

    def _stream(
        self,
        path: str,
        body: object,
        cancel: Cancellation,
        timeout: float,
        *,
        endpoint: str | None = None,
    ) -> Iterator[dict[str, object]]:
        """Lines of a streamed answer. Raises ``TaskCancelledError`` once cancelled."""
        connection = self._connection(timeout, endpoint)
        unregister = cancel.on_cancel(lambda: _abort(connection))
        with self._lock:
            self._active.add(cancel)
        try:
            if cancel.cancelled:
                raise TaskCancelledError("stopped before sending")
            connection.request(
                "POST",
                path,
                body=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            response = connection.getresponse()
            if response.status >= 400:
                raise _http_error(response.status, response.read())
            while True:
                line = response.readline()
                if cancel.cancelled:
                    raise TaskCancelledError("stopped")
                if not line:
                    return
                line = line.strip()
                if not line:
                    continue
                try:
                    data: object = json.loads(line.decode("utf-8"))
                except ValueError:
                    _log.debug("Unreadable line from Ollama ignored")
                    continue
                if isinstance(data, dict):
                    yield cast("dict[str, object]", data)
        except (OSError, http.client.HTTPException) as exc:
            if cancel.cancelled:
                raise TaskCancelledError("stopped") from exc
            raise
        finally:
            unregister()
            with self._lock:
                self._active.discard(cancel)
            connection.close()

    # ----------------------------------------------------------------- lists

    def models(self) -> list[ModelInfo]:
        payload = self._call("GET", "/api/tags")
        found: list[ModelInfo] = []
        for entry in _entries(payload, "models"):
            name = entry.get("name")
            if isinstance(name, str) and name:
                found.append(ModelInfo(name, _int(entry.get("size"))))
        return sorted(found, key=lambda m: m.name)

    def loaded(self) -> list[LoadedModel]:
        payload = self._call("GET", "/api/ps")
        found: list[LoadedModel] = []
        for entry in _entries(payload, "models"):
            name = entry.get("name") or entry.get("model")
            if isinstance(name, str) and name:
                found.append(
                    LoadedModel(
                        name, _int(entry.get("size")), parse_expiry(entry.get("expires_at"))
                    )
                )
        return found

    def supports_thinking(self, model: str) -> bool:
        """Whether ``think`` may be sent (other models refuse it)."""
        with self._lock:
            known = self._thinking.get(model)
        if known is not None:
            return known
        try:
            payload = self._call("POST", "/api/show", {"model": model})
        except ProviderError as exc:
            _log.debug("Capabilities of %s unknown: %s", model, exc.detail)
            return False
        capabilities: object = (
            cast("dict[str, object]", payload).get("capabilities")
            if isinstance(payload, dict)
            else None
        )
        supported = isinstance(capabilities, list) and "thinking" in cast(
            "list[object]", capabilities
        )
        with self._lock:
            self._thinking[model] = supported
        return supported

    # ----------------------------------------------------------------- memory

    def _prepare(self, model: str) -> str | int:
        """ADR-008 before an answer: who loaded the model, which keep_alive, one chat model."""
        try:
            in_memory = self.loaded()
        except ProviderError:
            in_memory = []  # the answer itself will say that Ollama does not answer
        current = next((m for m in in_memory if same_model(m.name, model)), None)
        with self._lock:
            ours = model in self._ours
            if current is None:
                self._ours.add(model)  # this answer loads it
                ours = True
            elif current.expires_at is None and ours:
                # AeroStudy never keeps a model forever: another application (Noor) loaded
                # it again after ours expired. It is theirs now.
                self._ours.discard(model)
                ours = False
            previous = self._chat_model
            self._chat_model = model
            unload_previous = bool(previous) and previous != model and previous in self._ours
        if unload_previous:
            loaded_previous = any(same_model(m.name, previous) for m in in_memory)
            if loaded_previous:
                self.unload(previous)
            else:
                with self._lock:
                    self._ours.discard(previous)
        return keep_alive_for(current, ours, datetime.now(UTC))

    def unload(self, model: str) -> bool:
        """Unload a model AeroStudy loaded (never another application's, ADR-008 rule 1)."""
        with self._lock:
            if model not in self._ours:
                _log.info("Not unloading %s: AeroStudy did not load it", model)
                return False
        try:
            self._call("POST", "/api/generate", {"model": model, "keep_alive": 0})
        except ProviderError as exc:
            _log.warning("Could not unload %s: %s", model, exc.detail)
            return False
        with self._lock:
            self._ours.discard(model)
        _log.info("Unloaded %s to free memory", model)
        return True

    def stop_all(self) -> None:
        """Stop every answer and download in progress (closing the application)."""
        with self._lock:
            active = list(self._active)
        for cancel in active:
            cancel.cancel()

    def release(self) -> list[str]:
        with self._lock:
            ours = sorted(self._ours)
        if not ours:
            return []  # nothing to free: Ollama is not even contacted
        try:
            in_memory = self.loaded()
        except ProviderError as exc:
            _log.info("Could not free memory, Ollama does not answer: %s", exc.detail)
            return []
        freed: list[str] = []
        for model in ours:
            if any(same_model(m.name, model) for m in in_memory):
                if self.unload(model):
                    freed.append(model)
            else:
                with self._lock:
                    self._ours.discard(model)  # already gone (expired or unloaded elsewhere)
        return freed

    # ----------------------------------------------------------------- answers

    def _profile_target(self, model: str) -> tuple[str, str] | None:
        """Pin the numeric loopback endpoint and require Ollama's explicit local source."""
        if not valid_model_name(model) or "cloud" in model.lower():
            return None
        url = self._base_url()
        parts = urlsplit(url)
        if not is_local_url(url) or parts.username is not None or parts.password is not None:
            return None
        if parts.hostname == "localhost":
            if parts.scheme != "http":
                return None
            url = f"http://127.0.0.1:{parts.port or 80}"
        # A double suffix cannot be mistaken for an ordinary tag by older servers.
        target = (model if ":" in model else model + ":latest") + ":local"
        try:
            raw = self._call("POST", "/api/show", {"model": target}, endpoint=url)
        except ProviderError:
            return None
        if not isinstance(raw, dict):
            return None
        data = cast("dict[str,object]", raw)
        if any(key.startswith("remote") for key in data):
            return None
        details = data.get("details")
        info = data.get("model_info")
        if not isinstance(details, dict) or not isinstance(info, dict):
            return None
        if cast("dict[str,object]", details).get("format") != "gguf":
            return None
        architecture = cast("dict[str,object]", info).get("general.architecture")
        if not isinstance(architecture, str) or not architecture.strip():
            return None
        return url, target

    def chat(
        self,
        model: str,
        messages: Sequence[ChatMessage],
        *,
        options: ChatOptions | None = None,
        local_profile: str = "",
        on_text: Callable[[str], None] | None = None,
        cancel: Cancellation | None = None,
    ) -> ChatResult:
        if not model:
            raise ProviderError("no chat model chosen", message_key="ai.error.no_model")
        options = options or ChatOptions()
        cancel = cancel or Cancellation()
        keep_alive = self._prepare(model)
        model_options: dict[str, object] = {
            "num_ctx": options.num_ctx,
            "num_thread": options.num_thread,
        }
        if options.num_predict is not None:
            model_options["num_predict"] = options.num_predict
        if options.temperature is not None:
            model_options["temperature"] = options.temperature
        body: dict[str, object] = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": True,
            "keep_alive": keep_alive,
            "options": model_options,
        }
        if self.supports_thinking(model):
            body["think"] = options.think
        endpoint = None
        if local_profile and messages and messages[0].role == "system":
            target = self._profile_target(model)
            if target:
                endpoint, body["model"] = target
                body["messages"] = [
                    {"role": m.role, "content": m.content + (local_profile if i == 0 else "")}
                    for i, m in enumerate(messages)
                ]
        started = time.perf_counter()
        raw = ""
        shown = ""
        first: float | None = None
        final: dict[str, object] | None = None
        received = False
        try:
            for data in self._stream(
                "/api/chat", body, cancel, ANSWER_TIMEOUT_S, endpoint=endpoint
            ):
                received = True
                error = data.get("error")
                if error:
                    raise ProviderError(str(error)[:300], message_key="ai.error.failed")
                message = data.get("message")
                content = (
                    cast("dict[str, object]", message).get("content")
                    if isinstance(message, dict)
                    else None
                )
                if isinstance(content, str) and content:
                    raw += content
                    visible = visible_text(raw)
                    if visible and visible != shown:
                        if first is None:
                            first = time.perf_counter() - started
                        shown = visible
                        if on_text is not None:
                            on_text(shown)
                if data.get("done") is True:
                    final = data
                    break
        except ProviderError as exc:
            exc.partial = shown
            raise
        except (OSError, http.client.HTTPException) as exc:
            key = "ai.error.interrupted" if received else "ai.error.unavailable"
            raise ProviderError(f"Ollama: {exc}", message_key=key, partial=shown) from exc
        if cancel.cancelled:
            raise TaskCancelledError("stopped")
        if final is None:
            raise ProviderError(
                "the answer stopped before its end",
                message_key="ai.error.interrupted",
                partial=shown,
            )
        usage = Usage(
            prompt_tokens=_int(final.get("prompt_eval_count")),
            answer_tokens=_int(final.get("eval_count")),
            first_token_s=first,
            total_s=time.perf_counter() - started,
            load_s=_seconds(final.get("load_duration")),
            generation_s=_seconds(final.get("eval_duration")),
            exact=True,
        )
        _log.info(
            "Answer from %s: %d+%d tokens, first text after %s s, %.1f s in all",
            model,
            usage.prompt_tokens,
            usage.answer_tokens,
            "-" if first is None else f"{first:.1f}",
            usage.total_s,
        )
        return ChatResult(visible_text(raw).strip(), model, usage)

    def embed(self, model: str, texts: Sequence[str]) -> list[list[float]]:
        return OllamaEmbedder(self._base_url(), model).embed(texts)

    # ----------------------------------------------------------------- download

    def pull(
        self,
        model: str,
        progress: Callable[[PullProgress], None] | None = None,
        cancel: Cancellation | None = None,
    ) -> None:
        if not valid_model_name(model):
            raise ProviderError(f"bad model name: {model!r}", message_key="ai.error.bad_name")
        cancel = cancel or Cancellation()
        totals: dict[str, int] = {}
        done: dict[str, int] = {}
        try:
            for data in self._stream(
                "/api/pull", {"model": model, "stream": True}, cancel, PULL_TIMEOUT_S
            ):
                error = data.get("error")
                if error:
                    detail = str(error)[:300]
                    key = (
                        "ai.error.pull_unknown"
                        if "not exist" in detail or "not found" in detail
                        else "ai.error.pull_failed"
                    )
                    raise ProviderError(detail, message_key=key, model=model)
                status = str(data.get("status") or "")
                digest = data.get("digest")
                if isinstance(digest, str) and digest:
                    total = _int(data.get("total"))
                    if total:
                        totals[digest] = total
                    done[digest] = _int(data.get("completed"))
                if progress is not None:
                    total_bytes = sum(totals.values()) or None
                    progress(PullProgress(status, sum(done.values()), total_bytes))
                if status == "success":
                    _log.info("Downloaded %s", model)
                    return
        except ProviderError:
            raise
        except (OSError, http.client.HTTPException) as exc:
            raise ProviderError(
                f"download stopped: {exc}", message_key="ai.error.pull_failed", model=model
            ) from exc
        raise ProviderError(
            "download ended without success", message_key="ai.error.pull_failed", model=model
        )


def _entries(payload: object, key: str) -> list[dict[str, object]]:
    if not isinstance(payload, dict):
        raise ProviderError("unexpected answer from Ollama", message_key="ai.error.failed")
    raw = cast("dict[str, object]", payload).get(key, [])
    if not isinstance(raw, list):
        raise ProviderError("unexpected answer from Ollama", message_key="ai.error.failed")
    return [cast("dict[str, object]", e) for e in cast("list[object]", raw) if isinstance(e, dict)]


def _http_error(status: int, raw: bytes) -> ProviderError:
    text = raw.decode("utf-8", errors="replace")
    try:
        decoded: object = json.loads(text)
        if isinstance(decoded, dict):
            text = str(cast("dict[str, object]", decoded).get("error", text))
    except ValueError:
        pass
    key = "ai.error.model_missing" if status == 404 else "ai.error.failed"
    return ProviderError(f"Ollama answered {status}: {text[:300]}", message_key=key)
