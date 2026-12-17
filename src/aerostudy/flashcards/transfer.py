"""Plain text Anki exchange and untrusted model output."""

import csv
import io
import json
from dataclasses import dataclass
from typing import cast

from aerostudy.core.errors import AeroStudyError

LIMIT = 2_000_000
SEPARATORS = {"comma": ",", "tab": "\t", "semicolon": ";"}


class TransferError(AeroStudyError):
    default_message_key = "flash.bad_file"


@dataclass(frozen=True)
class Draft:
    front: str
    back: str

    def checked(self) -> "Draft":
        for value in (self.front, self.back):
            if not value.strip() or "\0" in value or len(value) > 10000:
                raise TransferError()
            try:
                value.encode("utf8")
            except UnicodeError as exc:
                raise TransferError() from exc
        return self


def decode(data: bytes) -> list[Draft]:
    if len(data) > LIMIT:
        raise TransferError()
    try:
        stream = io.StringIO(data.decode("utf-8-sig"), newline="")
        sep = None
        while True:
            start = stream.tell()
            line = stream.readline()
            if not line:
                raise TransferError()
            if line.lower().startswith("#separator:"):
                sep = SEPARATORS.get(line.partition(":")[2].strip().lower())
                if not sep:
                    raise TransferError()
            if not line.startswith("#") and line.strip():
                stream.seek(start)
                break
        if not sep:
            sep = csv.Sniffer().sniff(line, delimiters="\t,;").delimiter
        rows: list[Draft] = []
        for fields in csv.reader(stream, delimiter=sep, strict=True):
            if not fields:
                continue
            if len(fields) < 2 or len(rows) >= 1000:
                raise TransferError()
            rows.append(Draft(fields[0], fields[1]).checked())
        if not rows:
            raise TransferError()
        return rows
    except (UnicodeError, csv.Error) as exc:
        raise TransferError() from exc


def encode(rows: list[Draft], separator: str) -> bytes:
    if not rows:
        raise TransferError(message_key="flash.no_text")
    name = next(k for k, v in SEPARATORS.items() if v == separator)
    out = io.StringIO(newline="")
    out.write(f"#separator:{name}\n#html:false\n")
    writer = csv.writer(out, delimiter=separator, quoting=csv.QUOTE_ALL)
    writer.writerows((r.front, r.back) for r in rows)
    return out.getvalue().encode("utf8")


def proposals(text: str) -> list[Draft]:
    try:
        values: object = json.loads(
            text.strip().removeprefix("\x60\x60\x60json").removesuffix("\x60\x60\x60")
        )
        if not isinstance(values, list) or not 1 <= len(cast(list[object], values)) <= 5:
            raise ValueError
        cards: list[Draft] = []
        for obj in cast(list[object], values):
            if not isinstance(obj, dict):
                raise ValueError
            row = cast(dict[str, object], obj)
            front, back = row.get("front"), row.get("back")
            if not isinstance(front, str) or not isinstance(back, str):
                raise ValueError
            cards.append(Draft(front, back).checked())
        return cards
    except (ValueError, RecursionError, TransferError) as exc:
        raise TransferError(message_key="flash.bad_reply") from exc
