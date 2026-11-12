#!/usr/bin/env python3
"""Compare a zip downloaded from Overleaf with the local project and optionally copy the changes back.

usage: import_overleaf.py DOWNLOAD.zip [--project thesis|thesis-annotation] [--diff] [--apply]

Overleaf: Menu > Download > Source gives the zip. Without --apply nothing is written: the script lists
files that were added, changed, or are missing on Overleaf. With --apply, added and changed files are
copied into the project; local-only files are never deleted. ref.bib is generated from Zotero
(scripts/thesis/sync_bib.py) and is never overwritten; changes to it are only reported.
Review the result afterwards with `git diff`.
"""

from __future__ import annotations

import argparse
import difflib
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKIP_DIRS = {"build", "__MACOSX", ".git"}
SKIP_SUFFIXES = {".aux", ".log", ".out", ".toc", ".lof", ".lot", ".bbl", ".bcf", ".blg", ".fls", ".fdb_latexmk",
                 ".synctex.gz", ".run.xml"}
GENERATED = {"ref.bib"}
TEXT_SUFFIXES = {".tex", ".bib", ".md", ".txt", ".cls", ".sty"}


def tracked(path: Path, root: Path) -> bool:
    rel = path.relative_to(root)
    if any(part in SKIP_DIRS for part in rel.parts) or path.name == ".DS_Store" or not path.is_file():
        return False
    return not any(path.name.endswith(s) for s in SKIP_SUFFIXES)


def unwrap(extracted: Path) -> Path:
    """Overleaf zips put files at the root; some tools add one wrapping folder."""
    entries = [p for p in extracted.iterdir() if p.name != "__MACOSX"]
    if len(entries) == 1 and entries[0].is_dir():
        return entries[0]
    return extracted


def listing(root: Path) -> dict[str, Path]:
    return {p.relative_to(root).as_posix(): p for p in root.rglob("*") if tracked(p, root)}


def same(a: Path, b: Path) -> bool:
    if a.suffix in TEXT_SUFFIXES:
        return a.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n") == \
               b.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    return a.read_bytes() == b.read_bytes()


def compare(local_root: Path, remote_root: Path) -> dict[str, list[str]]:
    local, remote = listing(local_root), listing(remote_root)
    result: dict[str, list[str]] = {"added": [], "changed": [], "local_only": []}
    for name, path in sorted(remote.items()):
        if name not in local:
            result["added"].append(name)
        elif not same(local[name], path):
            result["changed"].append(name)
    result["local_only"] = sorted(set(local) - set(remote))
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("zip", type=Path)
    parser.add_argument("--project", default="thesis", choices=("thesis", "thesis-annotation"))
    parser.add_argument("--diff", action="store_true", help="print unified diffs of changed text files")
    parser.add_argument("--apply", action="store_true", help="copy added and changed files into the project")
    args = parser.parse_args()

    project = REPO / args.project
    if not args.zip.exists():
        sys.exit(f"error: {args.zip} not found")
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(args.zip) as z:
            z.extractall(tmp)
        remote_root = unwrap(Path(tmp))
        result = compare(project, remote_root)

        for label, key in (("changed on Overleaf", "changed"), ("added on Overleaf", "added"),
                           ("only in the local project", "local_only")):
            print(f"\n{label}: {len(result[key])}")
            for name in result[key]:
                note = "  (generated, never applied)" if name in GENERATED and key != "local_only" else ""
                print(f"  {name}{note}")
        if args.diff:
            for name in result["changed"]:
                a, b = project / name, remote_root / name
                if a.suffix in TEXT_SUFFIXES:
                    diff = difflib.unified_diff(a.read_text(encoding="utf-8", errors="replace").splitlines(),
                                                b.read_text(encoding="utf-8", errors="replace").splitlines(),
                                                f"local/{name}", f"overleaf/{name}", lineterm="")
                    print("\n" + "\n".join(diff))
        if args.apply:
            applied = [n for n in result["changed"] + result["added"] if n not in GENERATED]
            for name in applied:
                target = project / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(remote_root / name, target)
            print(f"\napplied {len(applied)} file(s) to {project.relative_to(REPO)}; review with `git diff`")
        elif result["changed"] or result["added"]:
            print("\nNothing written. Re-run with --apply to copy these files into the project.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
