#!/usr/bin/env python3
"""Print a short summary of LaTeX and biber problems from the build logs.

usage: log_summary.py thesis.log [thesis.blg]
Lines use the form  path:line: severity [ID] message  where a location is known, so the
VS Code problem matcher can show them; otherwise a plain "severity [ID] message".
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

OVERFULL_MIN_PT = 5.0  # smaller overfull boxes are not visible

PATTERNS = [
    (re.compile(r"LaTeX Warning: Citation `([^']+)' .*undefined"), "warning", "TEX-CITE", "undefined citation: {0}"),
    (re.compile(r"LaTeX Warning: Reference `([^']+)' .*undefined"), "warning", "TEX-REF", "undefined reference: {0}"),
    (re.compile(r"LaTeX Warning: Label `([^']+)' multiply defined"), "error", "TEX-LABEL", "duplicate label: {0}"),
    (re.compile(r"Package thesis Warning: (.*)"), "warning", "TEX-PAGE", "{0}"),
    (re.compile(r"Missing character: (.*)"), "warning", "TEX-FONT", "missing glyph: {0}"),
    (re.compile(r"LaTeX Warning: There were undefined references"), "info", "TEX-RERUN", "undefined references remain after the last pass"),
]
OVERFULL = re.compile(r"Overfull \\hbox \(([\d.]+)pt too wide\).*lines? (\d+)")
BIBER_WARN = re.compile(r"(WARN|ERROR) - (.*)")


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    seen: set[tuple[str, str]] = set()
    out: list[str] = []

    def add(severity: str, ident: str, message: str) -> None:
        if (ident, message) not in seen:
            seen.add((ident, message))
            out.append(f"{severity} [{ident}] {message}")

    log = Path(argv[0])
    if log.exists():
        text = log.read_text(encoding="utf-8", errors="replace")
        for pattern, severity, ident, template in PATTERNS:
            for m in pattern.finditer(text):
                add(severity, ident, template.format(*m.groups()).strip())
        for m in OVERFULL.finditer(text):
            if float(m.group(1)) >= OVERFULL_MIN_PT:
                add("warning", "TEX-OVERFULL", f"overfull box {m.group(1)}pt (source line {m.group(2)})")
        for m in re.finditer(r"^([^\s:]+\.tex):(\d+): (.*)$", text, flags=re.M):
            add("error", "TEX-ERROR", f"{m.group(1)}:{m.group(2)}: {m.group(3)}")
    if len(argv) > 1 and Path(argv[1]).exists():
        for m in BIBER_WARN.finditer(Path(argv[1]).read_text(encoding="utf-8", errors="replace")):
            if "does not contain any citations" in m.group(2):
                continue  # expected while no chapter cites anything yet
            add("error" if m.group(1) == "ERROR" else "warning", "BIBER", m.group(2).strip())

    if out:
        print("\n-- build summary --")
        print("\n".join(out))
    else:
        print("\n-- build summary: no warnings --")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
