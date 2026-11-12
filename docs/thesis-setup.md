# Thesis writing environment

Quick start for writing the thesis in this repository. Details for the agent are in
`.claude/skills/` (`thesis-latex-workflow`, `thesis-introduction`, `thesis-literature-review`,
`academic-style-innopolis`) and `.claude/rules/` (`thesis-writing.md`, `literature-review.md`).

## What is where
| Path | Purpose |
|---|---|
| `thesis/` | Overleaf-ready LaTeX project (university template, 2024). Chapters in `thesis/chapters/`. |
| `thesis-annotation/` | The annotation document (Russian), same structure. |
| `scripts/thesis/` | Build, lint, bibliography, export, import, and title-page tools. |
| `docs/thesis-templates/` | Original university templates and the official `.docx` forms (kept for reference). |
| `.claude/skills/`, `.claude/rules/` | Writing standards Claude Code applies when drafting or reviewing. |
| `.mcp.json` | MCP servers for literature work: paper-search, Zotero (desktop API), context7. |

## Live preview
1. `scripts/thesis/build.sh --watch` rebuilds on every change to any file of the project, including edits
   the agent writes to disk.
2. Open `thesis/build/thesis.pdf` in Skim (Preferences > Sync > "Check for file changes") so the PDF
   reloads after each build.

Terminal equivalent: `scripts/thesis/build.sh` (`--watch` to rebuild continuously, `--clean` to reset).
Toolchain: TinyTeX (TeX Live 2026) with pdfLaTeX, latexmk, and biber, the same engine as Overleaf.
On a new machine: `scripts/thesis/setup_tex.sh`.

## Writing with the agent
- "Draft Chapter 1 following the `thesis-introduction` skill": it builds a research-space card first, then
  paragraph outlines, then LaTeX, then runs the checks.
- "Review Chapter 2 with `thesis-literature-review` and `academic-style-innopolis`."
- Checks you can run yourself:
  - `python3 scripts/thesis/style_lint.py thesis/chapters` (Innopolis style rules; `--min-severity info`
    shows heuristics; `--list-rules` lists every rule).
  - `python3 scripts/thesis/check_refs.py` (undefined citation keys are errors; `--all` lists unused entries).
- Suppress one finding with `% style-ignore: RULE-ID` on the line (research questions: `MISC03-QUESTION`).

## Bibliography
Zotero is the source. Re-export Better BibTeX to
`docs/adaptive-robust-mppi-review/adaptive_robust_mppi_bibliography.bib`, then run
`python3 scripts/thesis/sync_bib.py`. It writes `thesis/ref.bib` (never edit that file by hand) and drops
local PDF paths and notes. One-off corrections go to `scripts/thesis/ref_overrides.bib`.

## Title page
Edit `scripts/thesis/title/titledata.tex` (title, names in Russian and English, consultants, year), then run
`scripts/thesis/build_title.sh`. It writes `thesis/title.pdf` and `thesis-annotation/title.pdf`, reproducing
the official forms in `docs/thesis-templates/*.docx`. Russian names follow the official order
Surname Name Patronymic; add the supervisor's patronymic or degree there if the department asks for it.
If the department requires the Word export, fill the `.docx` and replace the PDFs.

## Supervisor review in Overleaf
1. `python3 scripts/thesis/export_overleaf.py` writes `dist/overleaf/thesis-overleaf-latest.zip`.
2. Overleaf: New Project, Upload Project; Menu: main document `thesis.tex`, compiler pdfLaTeX, TeX Live latest.
3. After the supervisor edits or comments: Menu, Download, Source, then
   `python3 scripts/thesis/import_overleaf.py <zip> --diff` to see what changed, and `--apply` to copy the
   changes into `thesis/`. Review with `git diff`.

## Page numbering
The university template needs the first page of Chapter 1 to carry its physical page number. When the build
warns `Chapter 1 starts on physical page N`, set `\ChapterOneStartPage` in `thesis/thesis.tex` to N.
