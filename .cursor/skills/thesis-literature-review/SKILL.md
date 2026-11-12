---
name: thesis-literature-review
description: Plans, drafts, and reviews the thesis Literature Review (Chapter 2) as a critical synthesis that builds the research gap, with evidence discipline for claims about papers, comparison tables, citation practice, and tense and hedging conventions. Use when writing or revising Chapter 2, summarizing or comparing papers, stating what is known or unknown in the literature, deriving the research gap, or checking claims about cited work.
---

# Thesis literature review (Chapter 2)

Purpose: show what is known, how the known pieces relate, where they fall short, and why the thesis fills
that gap. It is an argument built from sources, not a catalogue. It develops Move 1 (what is known) and
Move 2 (what is unknown) of the introduction (`thesis-introduction`) with evidence.

File: `thesis/chapters/chapter2.tex`. Use with `academic-style-innopolis`.
Evidence protocol for claims about papers: `.cursor/rules/literature-review.mdc` (read the PDF before a
method claim; one evidence row before any prose conclusion; tie every non-obvious sentence to a paper and a
section; keep papers whose PDF is missing as "needs PDF" and leave their method claims out).

## Where the evidence lives in this repository
- `docs/adaptive-robust-mppi-review/` : systematic review, decision memo, paper cards, comparison figures,
  15-minute reads (`paper-cards/study/15MIN_READS.md`), taxonomy figure.
- `docs/literature-pdfs/` : the PDFs; `thesis/ref.bib` : citable entries (generated from the Zotero export
  by `scripts/thesis/sync_bib.py`).
Study notes are working material: re-check a claim in the paper itself before it enters the chapter.

## Before writing
1. State the question the review answers (it derives from the research gap and the RQs).
2. Define scope: inclusion criteria, time window, and how papers were found (databases, queries, date), in
   one short paragraph at the start of the chapter.
3. Build the evidence table (one row per paper): method, plant or domain, uncertainty or setting, baseline,
   metric, platform (simulation or hardware), stated limitation, version read (published or preprint).
4. Choose the organizing principle (taxonomy, problem decomposition, or chronology of ideas). Prefer a
   taxonomy that exposes the dimension along which the thesis differs from prior work.
5. Draft the closing argument first: the gap in one precise sentence. Every section should lead to it.

## Structure
- Opening paragraph: what the chapter covers, the organizing principle, and the question it answers.
- Sections follow the taxonomy, general to specific. Each section ends with a synthesis sentence and a
  "so what for this thesis" sentence.
- One or two comparison tables with explicit columns (the dimensions of difference), referenced in the text.
- Closing section: summary table of what is covered and what is open, the gap stated precisely, and the
  bridge to the RQs of Chapter 1 and the method of Chapter 3.
- Overlap with Chapter 1: Chapter 1 states the conclusion about the literature briefly; Chapter 2 shows the
  evidence. Do not repeat paragraphs.

## Paragraph pattern for synthesis
`Claim about the group -> evidence from two to four works, compared on a stated dimension -> critical
evaluation (assumptions, evidence strength, limits) -> implication for this thesis.`
Compare; do not list. "A did X. B did Y." is a warning sign: rewrite as "Approach 1 (A, B) assumes ...,
whereas approach 2 (C) ..., which matters because ...".

## Evidence and fairness
- Report what the paper showed, with its setting: plant, simulation or hardware, number of trials, baselines.
- Do not state a method claim from an abstract alone; read the method and results sections.
- Report conflicting findings rather than hiding them; credit prior work accurately.
- A claim of novelty or of a gap ("no work addresses ...") needs the search that supports it; prefer
  "to the author's knowledge, the search described in Section X found no ...".
- Numbers carry their conditions ("97.5% success over four simulated tasks", not "97.5% success").
- Mark preprints; cite the published version when it exists; cite the version you read.

## Language
- Paraphrase; never reuse a source's sentence structure; quote only when the wording is the evidence.
- Author-prominent citations when the authors are the subject ("Gandhi et al.~\cite{...} bound ...");
  information-prominent otherwise ("... bounds the free energy~\cite{...}").
- Past tense for what studies did and found; present tense for the thesis's own statements and for
  established facts.
- Calibrated verbs: show / demonstrate (evidence in the paper), suggest / indicate (weaker), propose
  (a method), claim (when the paper asserts without sufficient support, use sparingly and fairly).
- Neutral tone about prior work; critique the method and the evidence, not the authors.

## Review checklist
- [ ] Scope, search description, and organizing principle stated at the start.
- [ ] Every paragraph synthesizes (compares) rather than lists.
- [ ] Every claim about a paper is traceable to a section of that paper; PDF read for method claims.
- [ ] Each section ends with a "so what"; the chapter ends with the gap and a bridge to the RQs.
- [ ] Comparison tables use explicit dimensions and are discussed in the text.
- [ ] Preprints marked; cite keys exist in `thesis/ref.bib`; `check_refs.py` reports no errors.
- [ ] No unsupported priority claims; negative or conflicting evidence reported.
- [ ] Terms and acronyms defined once, used consistently; matches the symbols of Chapter 3.
- [ ] Style linter, reference check, and build are clean.

## Common failures
- Annotated bibliography; chronological narration without argument; too many papers, no synthesis.
- Describing methods in more detail than the thesis needs; omitting the one comparison that matters.
- Gap claimed from absence of evidence without a stated search; or a gap that nobody needs filled.
- Citing a paper for a claim it does not make; citing only supportive work.
