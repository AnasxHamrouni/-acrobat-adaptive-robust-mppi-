#!/usr/bin/env python3
"""Render docs/platform-validation-report.md to the matching PDF.

Chrome prints the HTML, the same route as the literature-review PDF.
The previous fpdf2 file embedded a subset font that Cursor and Preview
draw as empty pages.
"""

from __future__ import annotations

import html
import re
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "docs" / "platform-validation-report.md"
OUT = ROOT / "docs" / "platform-validation-report.pdf"
CHROME = "/usr/bin/google-chrome"

CSS = """
@page { size: A4; margin: 14mm 14mm 16mm 14mm; }
html { font-family: "Liberation Sans", "Nimbus Sans", Arial, sans-serif;
       font-size: 10pt; color: #1c2024; }
body { margin: 0; line-height: 1.38; }
h1 { font-size: 18pt; margin: 0 0 6pt; color: #143454; }
h2 { font-size: 13pt; margin: 14pt 0 4pt; color: #143454;
     border-bottom: 1px solid #c5d0dc; padding-bottom: 2pt; }
h3 { font-size: 11pt; margin: 10pt 0 3pt; color: #143454; }
p { margin: 4pt 0 6pt; }
ul { margin: 3pt 0 7pt 16pt; padding: 0; }
li { margin: 1.5pt 0; }
table { border-collapse: collapse; width: 100%; margin: 4pt 0 8pt;
        font-size: 8.4pt; line-height: 1.28; }
tr { break-inside: avoid; }
th { background: #143454; color: #fff; text-align: left; font-weight: 600;
     padding: 3.5pt 4pt; }
td { border-bottom: 1px solid #dde3ea; padding: 3pt 4pt; vertical-align: top; }
tr:nth-child(even) td { background: #f4f7fa; }
code { font-family: "Liberation Mono", "Nimbus Mono", monospace; font-size: 0.92em; }
"""


def strip_link(text: str) -> str:
    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)


def inline(text: str) -> str:
    text = html.escape(strip_link(text))
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    return text


def to_html(md: str) -> str:
    parts: list[str] = ["<!doctype html><html lang='en'><head><meta charset='utf-8'>"]
    parts.append("<title>Platform validation report</title>")
    parts.append(f"<style>{CSS}</style></head><body>")
    lines = md.splitlines()
    i = 0
    para: list[str] = []

    def flush() -> None:
        if para:
            parts.append(f"<p>{inline(' '.join(para))}</p>")
            para.clear()

    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            flush()
            i += 1
            continue
        if line.startswith("#"):
            flush()
            level = len(line) - len(line.lstrip("#"))
            parts.append(f"<h{level}>{inline(line[level:].strip())}</h{level}>")
            i += 1
            continue
        if line.startswith("|"):
            flush()
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(set(c) <= set("-: ") for c in cells):
                    rows.append(cells)
                i += 1
            parts.append("<table>")
            for r, row in enumerate(rows):
                tag = "th" if r == 0 else "td"
                parts.append("<tr>" + "".join(f"<{tag}>{inline(c)}</{tag}>" for c in row) + "</tr>")
            parts.append("</table>")
            continue
        if line.startswith("- "):
            flush()
            parts.append("<ul>")
            while i < len(lines) and lines[i].startswith("- "):
                parts.append(f"<li>{inline(lines[i][2:].strip())}</li>")
                i += 1
            parts.append("</ul>")
            continue
        para.append(line.strip())
        i += 1
    flush()
    parts.append("</body></html>")
    return "\n".join(parts)


def print_pdf(html_path: Path, pdf_path: Path) -> None:
    profile = Path("/tmp/platform-report-chrome")
    profile.mkdir(parents=True, exist_ok=True)
    pdf_path.unlink(missing_ok=True)
    chrome = subprocess.Popen(
        [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--no-pdf-header-footer",
            f"--user-data-dir={profile}",
            f"--print-to-pdf={pdf_path}",
            html_path.as_uri(),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    last_size, deadline = -1, time.monotonic() + 40
    try:
        while time.monotonic() < deadline and chrome.poll() is None:
            time.sleep(0.4)
            size = pdf_path.stat().st_size if pdf_path.exists() else -1
            if size > 0 and size == last_size:
                break
            last_size = size
    finally:
        if chrome.poll() is None:
            chrome.terminate()
            try:
                chrome.wait(timeout=8)
            except subprocess.TimeoutExpired:
                chrome.kill()
    if not pdf_path.exists() or pdf_path.stat().st_size < 1000:
        err = chrome.stderr.read().decode("utf-8", errors="replace") if chrome.stderr else ""
        raise RuntimeError(f"Chrome did not write the PDF.\n{err[-2000:]}")


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        html_path = Path(tmp) / "report.html"
        html_path.write_text(to_html(SRC.read_text(encoding="utf-8")), encoding="utf-8")
        print_pdf(html_path, OUT)
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
