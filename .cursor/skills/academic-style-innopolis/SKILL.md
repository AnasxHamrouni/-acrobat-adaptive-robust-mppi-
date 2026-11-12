---
name: academic-style-innopolis
description: Enforces academic English style for the thesis using the Innopolis University Academic Style Reminder (nine groups of typical mistakes) and top-tier research-writing principles, and runs the repository style linter. Use when drafting, editing, proofreading, or reviewing any thesis text (introduction, literature review, methods, results, abstract), or when the user asks for clearer, more concise, or more formal writing.
---

# Academic style: Innopolis guide and top-tier research writing

Goal: prose that a supervisor reads without friction. Sources: the university guide
(<https://innopolis.university/en/writinghubhome/academicstylereminder/>, catalogued with examples in
[innopolis-rules.md](innopolis-rules.md)) and general research-writing norms
([top-tier-principles.md](top-tier-principles.md)).

## Workflow
1. Draft or edit the passage.
2. Run `python3 scripts/thesis/style_lint.py <file>` (add `--min-severity info` to see heuristics).
3. Fix every finding by **rewriting the sentence**. Do not delete content, swap one word mechanically,
   or change a number or a citation. A finding is a symptom; the fix is a clearer sentence.
4. A justified exception gets `% style-ignore: RULE-ID` on that line. Research questions are the usual
   one (`MISC03-QUESTION`); lists introduced by "research questions" are exempted automatically.
5. Re-run until clean, then read the passage aloud once and shorten whatever stumbles.
6. When reviewing text, report: location, rule ID, quote, proposed rewrite (a table).

Clean linter output does not mean good writing: the linter checks form, not logic, evidence, or structure.

## Voice for this thesis
- Single author: never "we/our" (`PRON01-WE`). Prefer impersonal subjects: "This chapter reviews ...",
  "Chapter 3 describes ...", "The controller ...". Use "I" only for actions and decisions ("I implemented
  ...", "I decided to analyze ..."), never for opinions ("I believe", "in my opinion").
- American spelling (analyze, optimization, behavior); keep one variety throughout.
- Formal register: no contractions, no questions in place of statements, no "you".
- Passive voice is fine when the actor is irrelevant; avoid "is done by X" (`RED02-PASSIVE-BY`).

## The nine groups at a glance (rule IDs in `style_lint.py`)
| Group | Rule of thumb | IDs |
|---|---|---|
| 1 Spoken English | no contractions; "such as" / "as follows", not "like"; "etc.", not "and so on"; no "you"; "enormous", not "huge" | S01 to S06 |
| 2 Subject errors | real subject early (within 5 words) and next to its verb (within 3); no "This is ..." or "It is possible to ..." or "There are ..."; no gerund or nominalization subjects | SUBJ01 to SUBJ10 |
| 3 Redundancy | no "the process of", "in order to", "a number of", "utilize"; purpose with "to + verb"; active over "by"-passive; sentences under about 40 words | RED01 to RED09 |
| 4 Pronouns | no "we" (single author), no "you", no "I believe" | PRON01, PRON03 |
| 5 Vocabulary | "required" for "necessary"; "extremely", not "very"; "substandard", not "bad"; "effective", not "good" | VOC01 to VOC06 |
| 6 Transitions | "Moreover / Furthermore / Additionally", not "Also," at a sentence start | TRANS01 |
| 7 Lists | complete sentence before a list ("are the following:"); bullets, not long in-line lists; parallel items; `;` between items and `.` at the end | LIST01 to LIST05 |
| 8 Numbers | digits for numbers above 10 and for numbers with units ("3 km/h"); words for 0 to 10; never start a sentence with a digit; exact figures, not "about 100" | NUM01 to NUM05 |
| 9 Miscellaneous | "data" is plural; no 's with inanimate nouns; statements, not questions; gender-neutral wording | MISC01 to MISC04 |

Additions beyond the guide: unsupported absolutes (`X-OVERCLAIM`), priority claims (`X-PRIORITY-CLAIM`),
cliche openers such as "In recent years" (`X-CLICHE-OPENER`), "this paper" in a thesis (`X-THIS-PAPER`),
acronyms used before they are defined (`X-ACRONYM`), and LaTeX hygiene (`L01` to `L07`: `word~\cite{}`,
`Chapter~\ref{}`, `20~ms`, no typed figure numbers, `\enquote{}` instead of straight quotes).

## Top-tier essentials
1. One idea per paragraph; the topic sentence comes first and the last sentence links forward.
2. Known information first, new information last in each sentence.
3. Concrete subject plus strong verb: "The controller rejects disturbances", not "Disturbance rejection is
   achieved by the controller".
4. Numbers beat adjectives: give the value, unit, and condition ("4.84 ms median per step on the Jetson").
5. Define every term and acronym at first use; one name per concept for the whole thesis.
6. Match the verb to the evidence: *prove* (theorem), *show / demonstrate* (own evidence), *indicate /
   suggest* (weaker), *may / might* (speculation).
7. Cite the source of the specific claim; name the authors when they are the subject; paraphrase.
8. Every comparison names a baseline and a metric.
More in [top-tier-principles.md](top-tier-principles.md).

## Fast rewrite patterns
| Before | After |
|---|---|
| There are three ways to solve this problem. | This problem has three solutions. |
| It is possible to retrieve data from sources. | Data can be retrieved from sources. |
| In order to protect the system, ... | To protect the system, ... |
| The process of data generation is explained below. | Data generation is explained below. |
| We believe this is cost-effective. | This solution is cost-effective ([evidence]). |
| Optimization of the workforce is a key goal. | The company aims at optimizing the workforce. |
| Food is destroyed by rodents. | Rodents destroy food. |
