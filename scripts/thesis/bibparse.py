"""Minimal BibTeX reader/writer shared by the thesis tools (standard library only)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_ENTRY_START = re.compile(r"@(\w+)\s*([{(])")
_FIELD_NAME = re.compile(r"([A-Za-z][\w\-:]*)\s*=\s*")


@dataclass
class Entry:
    type: str
    key: str
    fields: dict[str, str] = field(default_factory=dict)
    line: int = 1  # 1-based line of the "@type{key," header


def _skip_braced(text: str, pos: int) -> int:
    """Return the index just after the brace group that opens at text[pos]."""
    depth = 0
    while pos < len(text):
        c = text[pos]
        if c == "{" and text[pos - 1] != "\\":
            depth += 1
        elif c == "}" and text[pos - 1] != "\\":
            depth -= 1
            if depth == 0:
                return pos + 1
        pos += 1
    raise ValueError("unbalanced braces in BibTeX input")


def _read_value(text: str, pos: int) -> tuple[str, int]:
    if text[pos] == "{":
        end = _skip_braced(text, pos)
        return text[pos + 1 : end - 1], end
    if text[pos] == '"':
        depth, start, pos = 0, pos + 1, pos + 1
        while pos < len(text):
            c = text[pos]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
            elif c == '"' and depth == 0 and text[pos - 1] != "\\":
                return text[start:pos], pos + 1
            pos += 1
        raise ValueError("unterminated quoted BibTeX value")
    match = re.compile(r"[^,}\n]+").match(text, pos)
    if not match:
        raise ValueError("empty BibTeX value")
    return match.group(0).strip(), match.end()


def parse_bib(text: str) -> list[Entry]:
    entries: list[Entry] = []
    pos = 0
    while True:
        start = _ENTRY_START.search(text, pos)
        if not start:
            break
        etype = start.group(1).lower()
        if etype in {"comment", "preamble", "string"}:
            pos = _skip_braced(text, start.end() - 1) if start.group(2) == "{" else start.end()
            continue
        close = "}" if start.group(2) == "{" else ")"
        comma = text.index(",", start.end())
        entry = Entry(etype, text[start.end() : comma].strip(), {}, text.count("\n", 0, start.start()) + 1)
        pos = comma + 1
        while True:
            while pos < len(text) and text[pos] in " \t\r\n,":
                pos += 1
            if pos >= len(text) or text[pos] == close:
                pos += 1
                break
            name = _FIELD_NAME.match(text, pos)
            if not name:
                raise ValueError(f"cannot parse field in entry {entry.key!r} near: {text[pos:pos + 40]!r}")
            value, pos = _read_value(text, name.end())
            entry.fields[name.group(1).lower()] = value.strip()
        entries.append(entry)
    return entries


def format_entry(entry: Entry) -> str:
    width = max((len(k) for k in entry.fields), default=0)
    body = ",\n".join(f"  {k.ljust(width)} = {{{v}}}" for k, v in entry.fields.items())
    return f"@{entry.type}{{{entry.key},\n{body}\n}}\n"
