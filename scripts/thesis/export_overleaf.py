#!/usr/bin/env python3
"""Package a thesis LaTeX project as a zip that Overleaf opens directly.

usage: python3 scripts/thesis/export_overleaf.py [--project thesis|thesis-annotation] [--build] [--force]

The zip contains the project exactly as it is on disk (sources, figures, bibliography, title page)
without build output, so Overleaf compiles it with its own pdfLaTeX + biber. Output goes to
dist/overleaf/ (git-ignored); a PDF of the last local build is copied next to it for quick reading.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_refs  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
ORIGINALS = REPO / "docs/thesis-templates/original"
STUB_TITLES = {
    "thesis": ORIGINALS / "thesis_template/title.pdf",
    "thesis-annotation": ORIGINALS / "annotation_template/title.pdf",
}
EXCLUDE_DIRS = {"build", "__MACOSX", ".git", ".cache"}
EXCLUDE_SUFFIXES = {".aux", ".log", ".out", ".toc", ".lof", ".lot", ".bbl", ".bcf", ".blg", ".fls", ".fdb_latexmk",
                    ".synctex.gz", ".run.xml"}
SOURCE_BIB = REPO / "docs/adaptive-robust-mppi-review/adaptive_robust_mppi_bibliography.bib"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def include(path: Path, root: Path) -> bool:
    rel = path.relative_to(root)
    if any(part in EXCLUDE_DIRS for part in rel.parts) or path.name == ".DS_Store" or not path.is_file():
        return False
    return not any(path.name.endswith(s) for s in EXCLUDE_SUFFIXES)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", default="thesis", choices=("thesis", "thesis-annotation"))
    parser.add_argument("--build", action="store_true", help="run a full local build first and stop if it fails")
    parser.add_argument("--force", action="store_true", help="export even when the reference check reports errors")
    args = parser.parse_args()

    root = REPO / args.project
    if not (root / "thesis.tex").exists():
        sys.exit(f"error: {root / 'thesis.tex'} not found")

    problems = 0
    refs = [f for f in check_refs.check(root) if f.severity == "error"]
    for f in refs:
        print(f.text())
    if refs:
        problems += len(refs)
        print(f"{len(refs)} reference error(s)" + (" (ignored: --force)" if args.force else ""), file=sys.stderr)
    if refs and not args.force:
        return 1

    stub = STUB_TITLES[args.project]
    title = root / "title.pdf"
    if not title.exists():
        print("warning: title.pdf is missing; Overleaf will fail to compile")
    elif stub.exists() and sha256(title) == sha256(stub):
        print("warning: title.pdf is still the university placeholder (\"SHOULD BE REPLACED ON REQUIRED TITLE PAGE\")")
    title_data = REPO / "scripts/thesis/title/titledata.tex"
    if title_data.exists() and any(
        "TODO" in line for line in title_data.read_text(encoding="utf-8").splitlines()
        if not line.lstrip().startswith("%")
    ):
        print("warning: scripts/thesis/title/titledata.tex still has TODO fields; "
              "fill them in and run scripts/thesis/build_title.sh")
    if SOURCE_BIB.exists() and (root / "ref.bib").exists() and SOURCE_BIB.stat().st_mtime > (root / "ref.bib").stat().st_mtime:
        print("warning: the Zotero export is newer than ref.bib; run python3 scripts/thesis/sync_bib.py")

    if args.build:
        build = subprocess.run([str(REPO / "scripts/thesis/build.sh"), args.project])
        if build.returncode != 0:
            return build.returncode

    out_dir = REPO / "dist/overleaf"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    archive = out_dir / f"{args.project}-overleaf-{stamp}.zip"
    files = sorted(p for p in root.rglob("*") if include(p, root))
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.relative_to(root).as_posix())
    latest = out_dir / f"{args.project}-overleaf-latest.zip"
    shutil.copyfile(archive, latest)

    pdf = root / "build/thesis.pdf"
    if pdf.exists():
        shutil.copyfile(pdf, out_dir / f"{args.project}-preview.pdf")

    print(f"\nwrote {archive.relative_to(REPO)} ({len(files)} files, {archive.stat().st_size / 1024:.0f} KiB)")
    print(f"copy   {latest.relative_to(REPO)}")
    print("\nOverleaf: New Project -> Upload Project -> choose the zip.")
    print("Then Menu: Main document = thesis.tex, Compiler = pdfLaTeX, TeX Live = latest. Share with the supervisor from Share.")
    return 0 if problems == 0 or args.force else 1


if __name__ == "__main__":
    raise SystemExit(main())
