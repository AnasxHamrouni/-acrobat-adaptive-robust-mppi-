# Top-tier research writing: principles beyond the university guide

Use these when a passage passes the linter but still reads poorly. Order of revision: structure, then
paragraphs, then sentences, then words, then typography.

## Paragraphs
- One idea per paragraph. Sentence 1 states the point; the middle gives evidence; the last sentence
  states the consequence or links to the next paragraph.
- A reader skimming only the first sentences of a section should get its argument.
- Length: roughly 4 to 8 sentences. A one-sentence paragraph needs a reason.

## Sentences
- Old before new: begin with information the reader already has; end with the new point (stress position).
- Keep subject and verb close and early (guide: verb within 3 words, subject within 5 of the start).
- Strong verbs, concrete subjects: "The planner samples 768 sequences", not "Sampling of 768 sequences is
  performed".
- Cut padding: "it should be noted that", "in the field of", "a variety of", "is able to" (can), "due to the
  fact that" (because), "at this point in time" (now), "the fact that".
- Prefer sentences below about 30 words; the linter warns above 40.
- Parallel structure in lists, headings, and comparisons.

## Precision
- Replace adjectives with measurements: value, unit, condition, number of trials, and spread.
  "Fast" becomes "4.84 ms median per planning step on the Jetson (n = 1000)".
- Say what was compared with what: baseline, metric, setting (simulation or hardware).
- Report negative and null results with the same precision as positive ones.
- Do not generalize beyond the evidence: a result on one plant is a result on that plant.

## Claim strength
| Evidence | Verb |
|---|---|
| Theorem, derivation | prove, derive |
| Own experiment, measured | show, demonstrate, measure |
| Consistent but limited evidence | indicate, suggest |
| Plausible, untested | may, might, could (and say what would test it) |
Avoid "novel", "first", "state-of-the-art", "robust" (without defining robust to what), "significant"
(without a statistical test) unless the sentence carries the support. A priority claim ("the first to ...")
needs the search that supports it (databases, dates, queries).

## Terms, symbols, acronyms
- Define at first use: Model Predictive Path Integral (MPPI). After that, only the acronym.
- One name per concept for the whole thesis; do not alternate "controller", "policy", and "regulator".
- One symbol per quantity; define it right after the equation ("where \(x\) is the state"). Keep a symbol
  list if more than about ten symbols are used.

## Citations
- Cite the source of the specific claim, not the general topic. Check that the cited work supports the claim
  as written (read the section, not only the abstract).
- Author-prominent: "Gandhi et al.~\cite{...} bound the free energy ..." (use when the authors are the subject).
  Information-prominent: "... bounds the free energy~\cite{...}" (use when the fact matters).
- Paraphrase; quote only when the wording itself is the evidence. Never reuse a source's sentence structure.
- Distinguish what the authors showed from what this thesis infers ("This suggests that ...").
- Cite the version you read. Mark preprints; prefer the published version when it exists.

## Tense
- Present: established facts, definitions, what a figure shows, the document itself ("Chapter 3 describes").
- Past: what was done and found (own experiments, other studies: "Gandhi et al. showed ...").
- Future: only planned work, and only until the work is done; the final text uses the past.

## Figures, tables, equations
- Each float is referenced in the text before it appears, and the text says what to notice.
- Captions are self-contained: what is plotted, the conditions, the number of trials, the units.
- Axes carry labels and units; the same quantity has the same color and symbol everywhere; prefer vector
  graphics (PDF); check legibility at print size.
- Equations are part of a sentence and punctuated; number only equations that are referenced.
- Tables: align decimals, give units in headers, bold nothing without saying why; use `booktabs` rules.

## Introductions and abstracts (cross-check)
- The introduction is a funnel: broad context, specific problem, gap, purpose, contribution, structure.
- The abstract is self-contained: problem, gap, approach, main quantitative result, significance. No
  citations, no undefined acronyms, no future tense in the final version.

## Final checks
- Read aloud; shorten whatever stumbles.
- Search the file for "very", "really", "clearly", "obviously", "etc.", "thing", "good", "bad".
- Verify every number against its source (log, table, paper).
- Run `style_lint.py`, `check_refs.py`, and the LaTeX build with zero warnings.
