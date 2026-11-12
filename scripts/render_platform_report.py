#!/usr/bin/env python3
"""Render docs/platform-validation-report.md to the matching PDF.

Uses the standard PDF fonts (Helvetica), not an embedded subset. Finder,
Preview, and the IDE viewer on macOS leave the subset fonts from fpdf2 and
from headless Chrome undrawn, so those files look blank there. The agents
window uses a different viewer and still showed the text.
"""

from __future__ import annotations

import re
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "docs" / "platform-validation-report.md"
OUT = ROOT / "docs" / "platform-validation-report.pdf"

INK = (28, 32, 36)
MUTED = (70, 78, 86)
RULE = (210, 214, 218)
HEAD = (20, 52, 84)
BAND = (236, 241, 246)


def plain(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text).replace("`", "")
    text = text.replace("**", "")
    text = (
        text.replace("\u2212", "-")
        .replace("\u2248", "~")
        .replace("\u207b\u2074", "^-4")
        .replace("\u00a0", " ")
    )
    text.encode("cp1252")
    return text


class Report(FPDF):
    def __init__(self) -> None:
        super().__init__(format="A4", unit="mm")
        self.core_fonts_encoding = "cp1252"
        self.set_auto_page_break(auto=True, margin=16)
        self.set_margins(14, 14, 14)

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(*MUTED)
        self.cell(0, 5, f"{self.page_no()}", align="C")

    def ensure(self, height: float) -> None:
        if self.get_y() + height > self.h - 16:
            self.add_page()

    def heading(self, text: str, level: int) -> None:
        size = {1: 16, 2: 12}.get(level, 11)
        self.ln(1 if level == 1 else 2.4)
        self.ensure(14)
        self.set_x(self.l_margin)
        self.set_font("Helvetica", "B", size)
        self.set_text_color(*HEAD)
        self.multi_cell(
            0, 6.5 if level > 1 else 8, plain(text), align="L",
            new_x=XPos.LMARGIN, new_y=YPos.NEXT,
        )
        if level <= 2:
            self.set_draw_color(*HEAD)
            y = self.get_y()
            self.line(self.l_margin, y, self.w - self.r_margin, y)
        self.ln(1.8)
        self.set_text_color(*INK)

    def paragraph(self, text: str) -> None:
        self.set_font("Helvetica", "", 9.5)
        self.set_text_color(*INK)
        self.set_x(self.l_margin)
        self.multi_cell(0, 4.5, plain(text), align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(1.2)

    def bullet(self, text: str) -> None:
        text = plain(text)
        self.set_font("Helvetica", "", 9.5)
        self.set_text_color(*INK)
        width = self.epw - 5
        lines = self.multi_cell(width, 4.4, text, align="L", dry_run=True, output="LINES")
        self.ensure(len(lines) * 4.4 + 0.6)
        y = self.get_y()
        self.set_xy(self.l_margin, y)
        self.cell(5, 4.4, "\u2022")
        self.set_xy(self.l_margin + 5, y)
        self.multi_cell(width, 4.4, text, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(0.3)

    def table(self, rows: list[list[str]]) -> None:
        if not rows:
            return
        cols = len(rows[0])
        usable = self.epw
        if cols == 2:
            widths = [36, usable - 36]
        elif cols == 3:
            widths = [38, 32, usable - 70]
        elif cols == 4:
            widths = [usable * w for w in (0.12, 0.40, 0.20, 0.28)]
        elif cols == 5 and rows[0][0].lower().startswith("paper"):
            widths = [usable * w for w in (0.22, 0.24, 0.18, 0.16, 0.20)]
        elif cols == 5:
            widths = [usable * w for w in (0.34, 0.14, 0.14, 0.14, 0.24)]
        else:
            widths = [usable / cols] * cols
        self.ln(1)
        for r, row in enumerate(rows):
            heights = []
            for i, cell in enumerate(row):
                self.set_font("Helvetica", "B" if r == 0 else "", 8)
                lines = self.multi_cell(
                    widths[i] - 1.6,
                    3.6,
                    plain(cell),
                    align="L",
                    dry_run=True,
                    output="LINES",
                )
                heights.append(max(1, len(lines)) * 3.6 + 1.4)
            row_h = max(heights)
            self.ensure(row_h + 1)
            y0 = self.get_y()
            x = self.l_margin
            if r == 0:
                self.set_fill_color(*BAND)
            elif r % 2 == 0:
                self.set_fill_color(248, 249, 250)
            else:
                self.set_fill_color(255, 255, 255)
            self.rect(x, y0, usable, row_h, style="F")
            self.set_draw_color(*RULE)
            self.line(x, y0 + row_h, x + usable, y0 + row_h)
            for i, cell in enumerate(row):
                self.set_xy(x + 0.8, y0 + 0.6)
                self.set_font("Helvetica", "B" if r == 0 else "", 8)
                self.set_text_color(*HEAD if r == 0 else INK)
                self.multi_cell(widths[i] - 1.6, 3.6, plain(cell), align="L")
                x += widths[i]
            self.set_xy(self.l_margin, y0 + row_h)
        self.ln(2)


def parse(text: str) -> list[tuple]:
    blocks: list[tuple] = []
    lines = text.splitlines()
    i = 0
    para: list[str] = []

    def flush() -> None:
        if para:
            blocks.append(("p", " ".join(para)))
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
            blocks.append(("h", level, line[level:].strip()))
            i += 1
            continue
        if line.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(set(c) <= set("-: ") for c in cells):
                    rows.append(cells)
                i += 1
            blocks.append(("t", rows))
            continue
        if line.startswith("- "):
            flush()
            blocks.append(("b", line[2:].strip()))
            i += 1
            continue
        para.append(line.strip())
        i += 1
    flush()
    return blocks


def assert_standard_fonts(path: Path) -> None:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    allowed = {"/Helvetica", "/Helvetica-Bold", "/Helvetica-Oblique", "/Helvetica-BoldOblique"}
    seen = set()
    for page in reader.pages:
        fonts = page["/Resources"].get("/Font", {})
        for ref in fonts.values():
            font = ref.get_object()
            seen.add(str(font.get("/BaseFont")))
            if font.get("/Subtype") != "/Type1":
                raise SystemExit(f"embedded font left in the PDF: {font}")
            if "/FontFile" in font or "/FontFile2" in font or "/FontFile3" in font:
                raise SystemExit(f"font file embedded: {font.get('/BaseFont')}")
            if str(font.get("/BaseFont")) not in allowed:
                raise SystemExit(f"unexpected font {font.get('/BaseFont')}")
    if not seen:
        raise SystemExit("PDF has no fonts")


def main() -> None:
    import sys

    src = Path(sys.argv[1]) if len(sys.argv) > 1 else SRC
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else OUT
    pdf = Report()
    pdf.add_page()
    for block in parse(src.read_text(encoding="utf-8")):
        kind = block[0]
        if kind == "h":
            pdf.heading(block[2], block[1])
        elif kind == "p":
            pdf.paragraph(block[1])
        elif kind == "b":
            pdf.bullet(block[1])
        elif kind == "t":
            pdf.table(block[1])
    pdf.output(str(out))
    assert_standard_fonts(out)
    print(f"wrote {out} ({pdf.page_no()} pages)")


if __name__ == "__main__":
    main()
