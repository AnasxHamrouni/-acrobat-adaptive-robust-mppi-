---
description: Academic-writing, evidence-integrity, and LaTeX rules for thesis chapters (Innopolis style guide, CARS introduction, literature review, build and lint workflow)
paths:
  - "thesis/**/*.tex"
  - "thesis/**/*.bib"
  - "thesis-annotation/**/*.tex"
---

# Thesis writing

Before drafting, restructuring, or reviewing thesis text, read the matching skill in `.claude/skills/`:
`thesis-introduction` (Chapter 1), `thesis-literature-review` (Chapter 2), `academic-style-innopolis`
(any prose), `thesis-latex-workflow` (build, figures, citations, Overleaf).

## Always
1. Single author, formal register: no "we/our", no "you", no contractions, no questions in place of
   statements; "I" only for actions. American spelling. Rules and examples: `academic-style-innopolis`.
2. Subject and verb early and close; no "There is/are", "It is possible to", or "This is" as a sentence
   start; sentences under about 40 words; "to" instead of "in order to"; numbers 0 to 10 as words, larger
   or with units as digits; never start a sentence with a digit.
3. Define every term and acronym at first use; one name per concept; claims match the evidence
   (show, suggest, may); numbers carry units and conditions.

## Evidence integrity
- Never invent a citation, a number, a result, or a quotation. Cite only keys present in `thesis/ref.bib`;
  if a source is missing, say so and add a `% TODO(cite: ...)` instead.
- A claim about a paper needs that paper's method or results section read (see
  `.claude/rules/literature-review.md`). Novelty or gap claims trace to `docs/adaptive-robust-mppi-review/`.
- Results that do not exist yet are marked `% TODO(results)` and written as planned work.

## LaTeX
- Do not edit the preamble of `thesis.tex` or the university format; `ref.bib` is generated
  (`scripts/thesis/sync_bib.py`), so fix entries in Zotero or `scripts/thesis/ref_overrides.bib`.
- `word~\cite{key}`, `Chapter~\ref{chap:x}`, `20~ms`, `\enquote{...}`, labels `chap:/sec:/fig:/tab:/eq:`,
  no typed figure or section numbers.

## After every edit of prose
Run `python3 scripts/thesis/style_lint.py <file>` and `python3 scripts/thesis/check_refs.py`; fix findings by
rewriting the sentence (never by deleting meaning). Run `scripts/thesis/build.sh` after structural edits and
resolve warnings. Suppress a finding only with `% style-ignore: RULE-ID` and a stated reason.
Spelling (replaces the VS Code spell checker): `codespell thesis/chapters/`. LaTeX lint: `chktex -q <file>`.
