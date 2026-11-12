# Reference for the introduction skill

Sources: Innopolis introduction workshop slides (J. Swales' CARS model; introduction structure; hypothesis
forms from C. Wernhard, *How to Write a Research Paper in Computer Science*; "Which one is yours?" and "What
is your takeaway?" slides) and the Manchester Academic Phrasebank, section "Introducing work"
(<https://www.phrasebank.manchester.ac.uk/introducing-work/>). Swales' article:
<https://iuuk.mff.cuni.cz/~andrew/EAP/john-swales-cars-article.pdf>.

## "Which one is yours?" as a research-space card
Picture the research area as a circle of dots: checkmarks are what is known, question marks are what is
unknown. The thesis picks one question mark and turns it into a checkmark. Fill in before drafting:

```
TERRITORY    (broad area, why it matters, with 1-2 cited facts)         : ...
PROBLEM      (the specific problem inside the territory)                : ...
KNOWN        (3-6 results, each with a cite key, grouped by approach)    : ...
UNKNOWN      (the niche: limitation / gap / open question + evidence)    : ...
CONTRIBUTION (form 1 "first" with search evidence, or form 2 "better in
              <dimension> than <rivals> measured by <metric>")          : ...
TAKEAWAY     (one sentence a reader can repeat)                         : ...
```

## Functions of each CARS step, with example formulations
The workshop slides give these example formulations; treat them as functions to realize in your own words,
not text to copy.

### Move 1, establish a territory
- *1 Claiming centrality*: the topic is a continuing concern, a major area of interest, or has been studied
  for a long time ("Investigating X is a continuing concern within ...").
- *2 Making topic generalizations*: state what is generally true ("X plays a critical role in ...";
  "Xs have emerged as powerful platforms for ...").
- *3 Reviewing previous research*: report what studies found ("Recent research comparing X and Y has found
  ..."; "The existing body of research on X suggests that ...").

### Move 2, establish a niche
- *2a Counter-claiming*: show a limitation or flaw in claimed results ("While A and B believe the method to
  be accurate, a close examination shows ...").
- *2b Indicating a gap*: say what is not known ("The response of X to Y is not fully understood"; "It remains
  uncertain whether ...").
- *2c Question-raising*: findings that raise questions ("While A has established X, these findings raise
  questions, including ...").
- *2d Continuing a tradition*: more work is needed to verify or extend ("Earlier studies suggested X. To verify
  this finding, more work is needed").

### Move 3, occupy the niche
- *1A Outlining purposes*: "An objective of this study was to investigate ..."; "This thesis examines ...".
- *1B Announcing present research*: "This thesis reports on a study which ..."; "This thesis explores ...".
- *2 Announcing principal findings*: "This work makes an original contribution to ..."; with results, state the
  numbers.
- *3 Indicating the structure*: "Chapter 2 reviews ...; Chapter 3 describes ...".

## Introduction as a funnel, and the IMRaD questions
Each part of a paper answers one question; the introduction answers *why was this done?*
| Part | Question |
|---|---|
| Title | What is it about? |
| Abstract | What is it in a nutshell? (problem, gap, approach, main result, significance) |
| Introduction | Why did you do it? (problem, importance, known, unknown, RQs/hypotheses, contribution) |
| Methods | How did you do it? (enough detail to reproduce, with justification for each choice) |
| Results | What did you find? (findings with figures and tables; discussion belongs elsewhere) |
| Discussion | What does it mean, and so what? (objectives achieved, limitations, implications) |
| Conclusions | What are the major findings and their significance? (not a repeat of the discussion) |
The reader's takeaway after the introduction: what is known, what is unknown, what you add.

## Paragraph templates
**Move 1 paragraph (context to narrowing)**
`[Cited statement of the problem and its size/importance]. [Narrower statement: the sub-area]. [What is known:
approach A showed ... (cite); approach B showed ... (cite); compare them on one axis].`

**Move 2 paragraph (gap)**
`[Limitation shared by the reviewed approaches, with evidence]. [Why it matters for the problem]. [The gap in one
precise sentence: what has not been done, shown, or measured, and under which conditions].`

**Move 3 paragraphs**
- Purpose: `The goal of this thesis is to <verb> <object> under <conditions>.`
- RQs: numbered, each answerable with a metric: `RQ1: Does <X> improve <metric> compared with <baseline> ...?`
  (mark `% style-ignore: MISC03-QUESTION`, or introduce them as "the following research questions:").
- Hypotheses (form 2): `H1: <X> achieves a higher <behavior metric> than <rival> in <setting>.`
- Approach: platform, method, experiments, metrics, comparators, in four or five sentences.
- Contributions: a short list introduced by a complete sentence ("This thesis makes the following
  contributions:"), items ending in `;` and a final `.`.
- Structure: one sentence per chapter with `Chapter~\ref{chap:...}`.

## Section lengths (guidance; follow the supervisor's requirement if given)
| Section | Typical share of the chapter |
|---|---|
| Background and motivation | 30% |
| Problem and research gap | 20% |
| Goal, RQs, hypotheses | 15% |
| Approach | 10% |
| Contributions and results | 15% |
| Thesis structure | 5% to 10% |

## Tense in the introduction
Present for established facts and for the document ("Chapter 3 describes"); past for specific studies and
for what this work did and found ("Gandhi et al. bounded ..."; "The controller reached ..."); future only for
planned work while research is ongoing (replace before submission).

## Abstract (write last)
One paragraph, self-contained, no citations: (1) problem and why it matters, (2) gap, (3) approach, (4) main
quantitative result with conditions, (5) significance. Same moves as the introduction, compressed.
