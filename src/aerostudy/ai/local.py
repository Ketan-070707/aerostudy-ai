"""Where the AI runs: only a local Ollama may receive the student's documents."""

from __future__ import annotations

from typing import Final
from urllib.parse import urlsplit

LOCAL_HOSTS: Final = frozenset({"localhost", "127.0.0.1", "::1"})


def is_local_url(url: str) -> bool:
    """True when ``url`` points to this computer (loopback names and addresses only)."""
    return (urlsplit(url).hostname or "").lower() in LOCAL_HOSTS
