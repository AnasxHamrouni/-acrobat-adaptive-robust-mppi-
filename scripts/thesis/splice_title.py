#!/usr/bin/env python3
"""Replace the LaTeX-included title page(s) with thesis/title.pdf verbatim.

pdfpages re-boxes the Google-Doc title into the LaTeX paper geometry, which
shifts the layout. Local builds therefore overwrite those pages with the
untouched title.pdf after latexmk finishes.

Usage: splice_title.py TITLE.pdf BODY.pdf
BODY.pdf is updated in place.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: splice_title.py TITLE.pdf BODY.pdf", file=sys.stderr)
        return 2
    title_path = Path(sys.argv[1])
    body_path = Path(sys.argv[2])
    if not title_path.is_file():
        print(f"error: missing title PDF: {title_path}", file=sys.stderr)
        return 1
    if not body_path.is_file():
        print(f"error: missing body PDF: {body_path}", file=sys.stderr)
        return 1

    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError:
        print("error: pypdf is required to splice the title page (pip install pypdf)", file=sys.stderr)
        return 1

    title = PdfReader(str(title_path))
    body = PdfReader(str(body_path))
    n_title = len(title.pages)
    if n_title < 1:
        print(f"error: {title_path} has no pages", file=sys.stderr)
        return 1
    if len(body.pages) < n_title:
        print(
            f"error: body PDF has {len(body.pages)} page(s), "
            f"need at least {n_title} to replace the title",
            file=sys.stderr,
        )
        return 1

    out = PdfWriter()
    for page in title.pages:
        out.add_page(page)
    for page in body.pages[n_title:]:
        out.add_page(page)

    with tempfile.NamedTemporaryFile(
        delete=False, dir=str(body_path.parent), suffix=".pdf"
    ) as tmp:
        tmp_path = Path(tmp.name)
    try:
        with tmp_path.open("wb") as fh:
            out.write(fh)
        tmp_path.replace(body_path)
    finally:
        if tmp_path.exists() and tmp_path != body_path:
            tmp_path.unlink(missing_ok=True)

    print(f"spliced {n_title} title page(s) from {title_path.name} into {body_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
