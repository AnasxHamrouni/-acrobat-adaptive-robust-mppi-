#!/usr/bin/env python3
"""Install the TeX Live packages a document is missing, then rebuild until it compiles.

usage: tex_deps.py [ROOT.tex]     (default: thesis/thesis.tex)

Runs pdfLaTeX, reads "File `x.sty' not found" from the log, finds the owning package with
`tlmgr search --file`, installs it, and repeats (at most 15 rounds). Needs TinyTeX or another
TeX Live installation whose tlmgr may write; MacTeX installed with sudo needs `sudo tlmgr`.
"""

from __future__ import annotations

import glob
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MISSING = re.compile(r"(?:[Ff]ile `([^']+)' not found|I can't find file `([^']+)')")


def find_bin(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    for pattern in (
        str(Path.home() / "Library/TinyTeX/bin/*"),
        "/Library/TeX/texbin",
        "/usr/local/texlive/*/bin/*",
    ):
        for directory in glob.glob(pattern):
            candidate = Path(directory) / name
            if candidate.exists():
                os.environ["PATH"] = f"{directory}:{os.environ['PATH']}"
                return str(candidate)
    sys.exit(f"error: {name} not found; install TinyTeX or MacTeX first")


def owning_package(tlmgr: str, filename: str) -> str | None:
    name = filename if "." in filename else filename + ".tex"
    result = subprocess.run([tlmgr, "search", "--global", "--file", f"/{name}"], capture_output=True, text=True)
    for line in result.stdout.splitlines():
        if line and not line.startswith((" ", "\t", "tlmgr")) and line.endswith(":"):
            return line[:-1]
    return None


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "thesis/thesis.tex"
    pdflatex, tlmgr = find_bin("pdflatex"), find_bin("tlmgr")
    out = root.parent / "build"
    out.mkdir(exist_ok=True)
    for sub in root.parent.iterdir():  # \include writes <outdir>/<subdir>/*.aux
        if sub.is_dir() and not sub.name.startswith((".", "build")):
            (out / sub.name).mkdir(exist_ok=True)
    for round_no in range(1, 16):
        run = subprocess.run(
            [pdflatex, "-interaction=nonstopmode", "-halt-on-error", f"-output-directory={out}", root.name],
            cwd=root.parent, capture_output=True, text=True, errors="replace",
        )
        missing = {a or b for a, b in MISSING.findall(run.stdout + run.stderr)}
        if run.returncode == 0 or not missing:
            print("no missing packages" if run.returncode == 0 else "stopped: error is not a missing package")
            if run.returncode != 0:
                print(run.stdout[-1500:])
            return run.returncode
        packages = {p for f in missing if (p := owning_package(tlmgr, f))}
        print(f"round {round_no}: missing {sorted(missing)} -> installing {sorted(packages)}")
        if not packages:
            print("could not map the missing files to packages; install them manually with tlmgr")
            return 1
        subprocess.run([tlmgr, "install", *sorted(packages)], check=False)
    print("gave up after 15 rounds")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
