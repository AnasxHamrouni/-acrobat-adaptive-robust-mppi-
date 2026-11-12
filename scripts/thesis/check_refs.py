#!/usr/bin/env python3
"""Check citations and the bibliography of the thesis.

usage: python3 scripts/thesis/check_refs.py [--project thesis|thesis-annotation] [--strict]

Catches the failures that damage credibility: citing a key that does not exist (a typo or an
invented reference), duplicate or incomplete bibliography entries, and unused entries. It cannot
verify that a cited paper says what the sentence claims; that remains a reading task.
Output lines use  path:line:col: severity [ID] message  (VS Code problem-matcher format).
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bibparse import parse_bib  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
CITE = re.compile(r"\\(?:auto|paren|text|foot|smart|super)?cite[a-zA-Z]*\*?(?:\[[^\]]*\]){0,2}\{([^}]*)\}|\\nocite\{([^}]*)\}")
REQUIRED = {
    "article": [("author",), ("title",), ("journal", "journaltitle"), ("year", "date")],
    "inproceedings": [("author",), ("title",), ("booktitle",), ("year", "date")],
    "book": [("author", "editor"), ("title",), ("publisher",), ("year", "date")],
    "misc": [("author", "organization"), ("title",), ("year", "date")],
    "online": [("author", "organization"), ("title",), ("year", "date")],
    "techreport": [("author",), ("title",), ("institution",), ("year", "date")],
    "phdthesis": [("author",), ("title",), ("school", "institution"), ("year", "date")],
    "mastersthesis": [("author",), ("title",), ("school", "institution"), ("year", "date")],
}
DOI = re.compile(r"^10\.\d{4,9}/\S+$")


@dataclass
class Finding:
    path: str
    line: int
    col: int
    severity: str
    rule: str
    message: str

    def text(self) -> str:
        return f"{self.path}:{self.line}:{self.col}: {self.severity} [{self.rule}] {self.message}"


def citations(tex_files: list[Path]) -> dict[str, list[tuple[str, int, int]]]:
    """key -> [(relative path, line, col)] for every citation command outside comments."""
    found: dict[str, list[tuple[str, int, int]]] = {}
    for path in tex_files:
        text = path.read_text(encoding="utf-8")
        masked = re.sub(r"(?<!\\)%[^\n]*", lambda m: " " * len(m.group(0)), text)
        rel = str(path.relative_to(REPO)) if path.is_relative_to(REPO) else str(path)
        for m in CITE.finditer(masked):
            group = 1 if m.group(1) is not None else 2
            for key in (k.strip() for k in m.group(group).split(",")):
                if not key:
                    continue
                line = masked.count("\n", 0, m.start(group)) + 1
                col = m.start(group) - (masked.rfind("\n", 0, m.start(group)) + 1) + 1
                found.setdefault(key, []).append((rel, line, col))
    return found


def check(project: Path) -> list[Finding]:
    bib_path = project / "ref.bib"
    bib_rel = str(bib_path.relative_to(REPO)) if bib_path.is_relative_to(REPO) else str(bib_path)
    entries = parse_bib(bib_path.read_text(encoding="utf-8"))
    tex = sorted((project / "chapters").glob("*.tex")) + [project / "thesis.tex"]
    cited = citations([p for p in tex if p.exists()])
    nocite_all = "*" in cited
    findings: list[Finding] = []

    seen_keys: dict[str, int] = {}
    seen_doi: dict[str, str] = {}
    for e in entries:
        used = e.key in cited or nocite_all
        if e.key in seen_keys:
            findings.append(Finding(bib_rel, e.line, 1, "error", "BIB-DUPLICATE-KEY",
                                    f"key '{e.key}' is already defined on line {seen_keys[e.key]}"))
        seen_keys[e.key] = e.line
        doi = e.fields.get("doi", "").lower()
        if doi:
            if not DOI.match(doi):
                findings.append(Finding(bib_rel, e.line, 1, "warning", "BIB-BAD-DOI", f"{e.key}: DOI '{doi}' is not of the form 10.xxxx/..."))
            elif doi in seen_doi:
                findings.append(Finding(bib_rel, e.line, 1, "warning", "BIB-DUPLICATE-DOI", f"{e.key} and {seen_doi[doi]} share DOI {doi}"))
            seen_doi[doi] = e.key
        sev = "warning" if used else "info"
        for options in REQUIRED.get(e.type, []):
            if not any(e.fields.get(o) for o in options):
                findings.append(Finding(bib_rel, e.line, 1, sev, "BIB-MISSING-FIELD", f"{e.key}: missing {' or '.join(options)}"))
        if (e.type == "article" and used and not (e.fields.get("volume") and e.fields.get("pages"))
                and not e.fields.get("eprint") and not doi.startswith("10.48550/arxiv")):
            findings.append(Finding(bib_rel, e.line, 1, "info", "BIB-NO-VOLUME-PAGES", f"{e.key}: article without volume/pages (early access?)"))
        if (e.fields.get("eprint") or doi.startswith("10.48550/arxiv")) and used:
            findings.append(Finding(bib_rel, e.line, 1, "info", "BIB-PREPRINT", f"{e.key} is an arXiv preprint; cite the published version if one exists"))
        if re.search(r"todo|article title|title of", e.fields.get("title", ""), re.I):
            findings.append(Finding(bib_rel, e.line, 1, "error", "BIB-PLACEHOLDER", f"{e.key}: placeholder title"))
        if not used:
            findings.append(Finding(bib_rel, e.line, 1, "info", "BIB-UNUSED", f"{e.key} is never cited"))

    for key, places in cited.items():
        if key != "*" and key not in seen_keys:
            for rel, line, col in places:
                findings.append(Finding(rel, line, col, "error", "REF-UNDEFINED-KEY", f"citation key '{key}' is not in {bib_rel}"))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", default="thesis", choices=("thesis", "thesis-annotation"))
    parser.add_argument("--strict", action="store_true", help="exit 1 on warnings too")
    parser.add_argument("--all", action="store_true", help="also print info lines (unused entries, preprints)")
    args = parser.parse_args(argv)

    findings = check(REPO / args.project)
    order = {"error": 0, "warning": 1, "info": 2}
    shown = [f for f in findings if args.all or f.severity != "info"]
    for f in sorted(shown, key=lambda f: (order[f.severity], f.path, f.line)):
        print(f.text())
    n = {s: sum(1 for f in findings if f.severity == s) for s in order}
    print(f"\n{n['error']} error(s), {n['warning']} warning(s), {n['info']} info"
          + ("" if args.all or not n["info"] else " (use --all to list info)"), file=sys.stderr)
    failing = n["error"] or (args.strict and n["warning"])
    return 1 if failing else 0


if __name__ == "__main__":
    raise SystemExit(main())
