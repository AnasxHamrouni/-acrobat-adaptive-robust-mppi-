---
name: thesis-introduction
description: Plans, drafts, and reviews the thesis Introduction (Chapter 1) with Swales' CARS model (establish a territory, establish a niche, occupy the niche), the Innopolis workshop structure for introductions, and computer-science hypothesis forms. Use when writing or revising Chapter 1, the problem statement, research gap, research questions, hypotheses, contributions, scope, thesis outline, or the framing of the abstract.
---

# Thesis introduction (Chapter 1)

The introduction creates a research space and places the thesis inside it. A reader who stops after
Chapter 1 must be able to state the **takeaway**: the problem, what is known, what is unknown, what this
thesis contributes, how that is evidenced, and why it matters.

File: `thesis/chapters/chapter1.tex` (skeleton already follows the structure below). Apply together with
`academic-style-innopolis` (sentence level) and, for claims about papers, `.cursor/rules/literature-review.mdc`.
Slide-derived tables, phrase functions, and templates are in [reference.md](reference.md).

## Step 0: collect inputs (ask for what is missing; never invent)
1. The problem and why it matters (one sentence each).
2. What is known: 3 to 6 key prior results, each with a key present in `thesis/ref.bib`.
3. What is unknown (the niche) and the evidence for it. In this repository the literature evidence is in
   `docs/adaptive-robust-mppi-review/` (decision memo, paper cards, bibliography). A gap statement must
   trace to it.
4. Goal, research questions (RQs), hypotheses.
5. Approach: platform, method, experiments, metrics.
6. Contributions and results (numbers, with conditions) if they exist.
7. Thesis structure (the chapters as they currently are).

## CARS: three moves (Swales, "create a research space")
| Move | Steps (use one or more) | Question it answers |
|---|---|---|
| 1 Establish a territory | 1 claim centrality; 2 make topic generalizations; 3 review previous research | What is the problem? Why is it important? What is known? |
| 2 Establish a niche | 2a counter-claim; 2b indicate a gap; 2c raise a question; 2d continue a tradition | What is unknown? |
| 3 Occupy the niche | 1A outline purposes *or* 1B announce present research; 2 announce principal findings; 3 indicate the structure | What do I contribute? |

The territory contains the niche and the niche contains the thesis. Move 1 narrows from broad to specific
and stops at the sub-area where the thesis sits. Move 2 must follow from Move 1 (the gap is a gap *in what
was just reviewed*). Move 3 answers the gap directly.

## Chapter structure (workshop order) and where it lives
| # | Element | CARS | Section in `chapter1.tex` |
|---|---|---|---|
| 1 | Background: broad and specific information; problem, its importance, what is known | Move 1 | Background and Motivation |
| 2 | Unknown: problems with previous work and unknown factors | Move 2 | Problem and Research Gap |
| 3 | Research questions, hypotheses, purpose of the study | Move 3 (1A/1B) | Goal, Research Questions, and Hypotheses |
| 4 | Experimental or design approach | Move 3 | Approach |
| 5 | Results and conclusions: main findings related to the purpose | Move 3 (2) | Contributions and Results |
| 6 | Significance and implications | Move 3 (2) | closes Contributions and Results |
| 7 | Outline of the thesis | Move 3 (3) | Thesis Structure |
Sections may be merged or renamed if the supervisor asks; keep the order and the content.

## Hypothesis and contribution forms (Wernhard, computer science)
Experimental hypotheses take one of two forms:
1. *First time*: technique or system X automates task A for the first time ("no one has done this before").
2. *Better along a dimension*: X automates task A better than each of its rivals along one of: **behavior**
   (higher success rate, better output quality), **coverage** (wider range of examples), **efficiency**
   (faster, less space), **dependability** (more reliable, safe, secure), **maintainability** (easier to
   adapt and extend), **usability** (easier to use).

Rules for the contribution list:
- At most three. Each is a verb-led, testable claim in form 1 or 2, tied to one RQ and to one evaluation in
  Chapter 5.
- Name the comparators, the metric, and the setting (simulation or hardware). Numbers once they exist.
- Form 1 ("first") needs the search that supports it (databases, dates, queries); otherwise use form 2.
- Do not list a component, tool, or implementation detail as a contribution.

## Drafting workflow
1. **Research-space card** (template in reference.md): territory, problem, known, unknown with evidence,
   contribution (form 1 or 2), takeaway sentence. Show it to the user and get approval before prose.
2. **Paragraph outline** per section: topic sentence, evidence keys, link sentence. Approve or adjust.
3. **Draft in LaTeX** into the matching section. Keep `\label{}` names (`sec:intro-...`) and cross-references
   (`Chapter~\ref{chap:lr}`). Cite with `word~\cite{key}`; use only keys that exist in `thesis/ref.bib`.
4. **Unfinished research**: write results and findings as planned deliverables in the hypothesis form and
   mark the line `% TODO(results)`. When results exist, replace future tense with past tense and numbers.
5. **Check**: `python3 scripts/thesis/style_lint.py thesis/chapters/chapter1.tex`,
   `python3 scripts/thesis/check_refs.py`, and a clean build (`scripts/thesis/build.sh`).
6. **Review** with the checklist below. Report what was changed and what remains open.

## Paragraph shapes (details in reference.md)
- Move 1: *Context claim (cited) -> narrowing statement -> what is known (cited, compared, not listed)*.
- Move 2: *Limitation or open question in the known work (cited) -> why it matters -> the gap stated precisely*.
- Move 3: *Purpose -> RQs/hypotheses -> approach -> contributions -> outline*.

## Review checklist
- [ ] Takeaway: one sentence states problem, gap, contribution, and evidence.
- [ ] Opening is a concrete, cited statement of the problem, not a cliche ("In recent years ...").
- [ ] Moves in order; the gap follows from the reviewed work; no gap claimed without evidence.
- [ ] Every RQ is answerable, names a metric, and maps to a contribution and to an experiment.
- [ ] Contributions: three or fewer, testable, comparators and metrics named, no "first" without a search.
- [ ] Known and unknown are separated clearly; prior work is credited accurately (not diminished, not inflated).
- [ ] Scope and limitations stated in a few sentences.
- [ ] Terms and acronyms defined at first use; one name per concept.
- [ ] Thesis structure: one sentence per chapter, with `\ref`, matching the actual chapters.
- [ ] Length proportionate (an introduction is a small fraction of the thesis); no results discussion here.
- [ ] Style linter, reference check, and build are clean.

## Common failures
- Starting too broad and never narrowing; or listing papers instead of building toward the gap.
- A gap that is only "nobody did exactly this" without explaining why it matters.
- Contributions that are activities ("implemented X") rather than claims ("X improves Y by Z under W").
- Promising results the evaluation chapter does not deliver; hedging verbs that contradict the claim.
- Mixing the literature review (Chapter 2) into the introduction: Chapter 1 states conclusions about the
  literature, Chapter 2 shows the evidence.
