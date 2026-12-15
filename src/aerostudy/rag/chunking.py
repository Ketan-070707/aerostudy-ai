"""Cutting a unit's text (page, slide, sheet, section) into passages for the search.

A passage never leaves its unit, so a search result always knows its page. It is cut at
paragraph ends when possible, otherwise at sentence ends, otherwise at spaces, and the next
passage repeats the end of the previous one (``overlap``) so that a sentence cut in two can
still be found whole.
"""

from __future__ import annotations

import re
from typing import Final

TARGET_CHARS: Final = 800
OVERLAP_CHARS: Final = 120
MIN_CHARS: Final = 20  # shorter units are kept only if they hold some text

_SENTENCE_END = re.compile(r"(?<=[.!?;:])\s+")


def chunk_text(text: str, size: int = TARGET_CHARS, overlap: int = OVERLAP_CHARS) -> list[str]:
    """The passages of one unit, in order. Empty or blank text gives no passage."""
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError("size must be positive and overlap smaller than size")
    clean = _normalise(text)
    if not clean.strip():
        return []
    if len(clean) <= size:
        return [clean.strip()]
    pieces = _pieces(clean, size)
    chunks: list[str] = []
    current = ""
    fresh = False  # current holds text not yet in a passage (not only the overlap)
    for piece in pieces:
        if fresh and len(current) + 1 + len(piece) > size:
            chunks.append(current.strip())
            current = _tail(current, overlap)
            if len(current) + 1 + len(piece) > size:
                current = ""  # the overlap would push the piece over the size
        current = f"{current} {piece}".strip() if current else piece
        fresh = True
    if fresh:
        chunks.append(current.strip())
    return [c for c in chunks if c]


def _normalise(text: str) -> str:
    """Spaces collapsed inside lines; paragraph breaks kept as a blank line."""
    paragraphs = re.split(r"\n\s*\n", text.replace("\r", ""))
    lines = (" ".join(p.split()) for p in paragraphs)
    return "\n\n".join(line for line in lines if line)


def _pieces(text: str, size: int) -> list[str]:
    """Paragraphs, sentences of paragraphs too long, words of sentences too long."""
    pieces: list[str] = []
    for paragraph in text.split("\n\n"):
        if len(paragraph) <= size:
            pieces.append(paragraph)
            continue
        for sentence in _SENTENCE_END.split(paragraph):
            if len(sentence) <= size:
                pieces.append(sentence)
            else:
                pieces.extend(_words(sentence, size))
    return [p for p in pieces if p]


def _words(sentence: str, size: int) -> list[str]:
    parts: list[str] = []
    current = ""
    for word in sentence.split(" "):
        while len(word) > size:  # a single "word" longer than a passage (formula, URL…)
            if current:
                parts.append(current)
                current = ""
            parts.append(word[:size])
            word = word[size:]
        if current and len(current) + 1 + len(word) > size:
            parts.append(current)
            current = word
        else:
            current = f"{current} {word}" if current else word
    if current:
        parts.append(current)
    return parts


def _tail(text: str, overlap: int) -> str:
    """The last ``overlap`` characters of ``text``, starting at a word."""
    if overlap == 0 or len(text) <= overlap:
        return "" if overlap == 0 else text
    tail = text[-overlap:]
    space = tail.find(" ")
    return tail[space + 1 :] if 0 <= space < len(tail) - 1 else tail
