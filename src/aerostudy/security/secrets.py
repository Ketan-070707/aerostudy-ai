"""Secrets (such as the Moodle key) encrypted by Windows for the current user (DPAPI).

The file holds only what ``CryptProtectData`` returns: another Windows account, or a copy of
the file on another computer, cannot read it. Nothing is ever written in clear, logged or put
in the settings. No dependency: DPAPI is called through ``ctypes``.
"""

from __future__ import annotations

import ctypes
import logging
import re
import sys
from ctypes import wintypes
from pathlib import Path
from typing import Final

from aerostudy.core.errors import AeroStudyError

_log = logging.getLogger(__name__)

_ENTROPY: Final = b"AeroStudy secret v1"  # ties the data to this application
_NAME: Final = re.compile(r"^[a-z][a-z0-9_]{0,40}$")
MAX_SECRET: Final = 4096  # characters
CRYPTPROTECT_UI_FORBIDDEN: Final = 0x1


class SecretError(AeroStudyError):
    default_message_key = "secrets.error"


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _blob(data: bytes) -> tuple[_Blob, ctypes.Array[ctypes.c_char]]:
    buffer = ctypes.create_string_buffer(data, len(data))
    return _Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char))), buffer


def _call(protect: bool, data: bytes) -> bytes:
    if sys.platform != "win32":
        raise SecretError("DPAPI is only available on Windows")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    source, _keep = _blob(data)
    entropy, _keep_entropy = _blob(_ENTROPY)
    result = _Blob()
    function = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    ok = function(
        ctypes.byref(source),
        None,
        ctypes.byref(entropy),
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(result),
    )
    if not ok:
        raise SecretError(f"DPAPI call failed (error {ctypes.get_last_error()})")
    try:
        return ctypes.string_at(result.pbData, result.cbData)
    finally:
        kernel32.LocalFree(result.pbData)


class SecretStore:
    """Named secrets, one encrypted file each, in ``folder``."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def _path(self, name: str) -> Path:
        if not _NAME.fullmatch(name):
            raise ValueError(f"invalid secret name {name!r}")
        return self.folder / f"{name}.bin"

    def save(self, name: str, value: str) -> None:
        if not value or len(value) > MAX_SECRET:
            raise SecretError("empty or too long secret", message_key="secrets.invalid")
        path = self._path(name)
        encrypted = _call(True, value.encode("utf-8"))
        self.folder.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_bytes(encrypted)
        temporary.replace(path)
        _log.info("Secret %s saved (encrypted by Windows)", name)

    def load(self, name: str) -> str | None:
        """The secret, or ``None`` when there is none or it cannot be read any more."""
        path = self._path(name)
        if not path.is_file():
            return None
        try:
            return _call(False, path.read_bytes()).decode("utf-8")
        except (SecretError, UnicodeDecodeError, OSError) as error:
            _log.warning("Secret %s unreadable (%s): ignored", name, type(error).__name__)
            return None

    def has(self, name: str) -> bool:
        return self._path(name).is_file()

    def delete(self, name: str) -> None:
        path = self._path(name)
        path.unlink(missing_ok=True)
        _log.info("Secret %s deleted", name)
