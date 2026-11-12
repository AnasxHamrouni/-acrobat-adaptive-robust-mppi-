# Innopolis Academic Style Reminder: catalogue with linter rule IDs

Source: <https://innopolis.university/en/writinghubhome/academicstylereminder/> ("Nine groups of typical
stylistic mistakes to avoid"). Each row: the mistake, an example, the correction, and the rule ID in
`scripts/thesis/style_lint.py`. Rules marked *manual* cannot be detected automatically; check them while
reading. `tests/test_thesis_style_lint.py` contains these examples as test cases.

## 01 Using spoken English
| # | Mistake | Error | Correction | ID |
|---|---|---|---|---|
| 1 | Contractions | This solution isn't the most effective one. | This solution is not the most effective one. | S01 |
| 2 | Forms of there is/are | There are three ways to solve this problem. | This problem has three solutions. | S02 |
| 3 | The word *like* | ... formulated like this: / rodents like rats | ... formulated as follows: / rodents, such as rats | S03 |
| 4 | *and so on* instead of *etc.* | ... Bluetooth, and so on. | ... Bluetooth, etc. | S04 |
| 5 | *you* | ... about which you can find enough information | ... about which the Internet provides enough information; the designer / user / programmer should be aware | S05 |
| 6 | *huge* | a huge amount of unneeded connections | an enormous amount of unneeded connections | S06 |

## 02 Subject errors
| # | Mistake | Error | Correction | ID |
|---|---|---|---|---|
| 1 | Isolated demonstrative pronoun as subject | This seems to be a mistake. | This tactics seems to be a mistake. | SUBJ01 |
| 2 | Forms of there is/are | There are three ways ... | This problem has three solutions. | S02 |
| 3 | Gerund phrase as subject | Eating uncooked horse meat can cause health problems with students. | If students eat uncooked horse meat, they can have health problems. | SUBJ03 |
| 4 | Ineffective nominalization as subject + BE | Optimization of the workforce is a key goal of the company. | The company primarily aims at optimizing the workforce. | SUBJ04 |
| 5 | Subject too far from the verb (at most 3 words) | Lecturers in the electronics department of the university where interviews took place took a similar view to those in biology. | The interviews took place both in the electronics and in the biology departments. In both departments, the lecturers took a similar view. | *manual* |
| 6 | Subject too far from the sentence start (at most 5 words) | Although reasonable under certain unfortunate circumstances ..., this solution should generally be avoided. | This solution should be generally avoided. However, it can be reasonable under certain circumstances. | SUBJ06 |
| 7 | Long subject (clause modifying the subject) | Searches for the ready-made datasets that could fit to the mathematical formulation of the problem were unsuccessful. | Researchers failed to find the ready-made datasets that could fit to the mathematical formulation. | SUBJ07 |
| 8 | Expletive (empty) subject | It is possible to retrieve data from different sources. | Data can be retrieved from different sources. | SUBJ08 |
| 9 | Transitional phrase between subject and verb | This solution, though reasonable under certain unfortunate circumstances, should generally be avoided. | Split into two sentences; start the second with "However". | SUBJ09 |
| 10 | Parenthetical expression between subject and verb | However, traditional numerical methods, due to a number of simplifications and assumptions, introduce an error ... | However, traditional numerical methods introduce an error ... due to several simplifications and assumptions. | SUBJ10 |

## 03 Redundancies and wordiness
| # | Mistake | Error | Correction | ID |
|---|---|---|---|---|
| 1 | The word *process* | The process of data generation is explained with the following plan: | Data generation is explained with the following plan: | RED01 |
| 2 | Ineffective passive | Food is destroyed by rodents. | Rodents destroy food. | RED02 |
| 3 | Purpose with *for + noun / gerund* | ... tools used for model development. | ... tools used to develop models. | RED03 |
| 4 | *utilize* | OR-Tools model utilize only the CPU | OR-Tools model use only the CPU | RED04 |
| 5 | *in order to* | In order to protect the system, ... | To protect the system, ... | RED05 |
| 6 | *a number of* | This problem has a number of solutions. | This problem has several solutions. | RED06 |
| 7 | *and so on* instead of *etc.* | see 01.4 | see 01.4 | S04 |
| 8 | *of* where conversion or a gerund works | Users of the plugin rated plugin predictions. / Confidentiality means protection of private information. | The plugin users rated plugin predictions. / Confidentiality means protecting private information. | RED08 |
| 9 | Very long sentence (more than 2 clauses, more than 3 lines) | To reach these goals, I decided to analyze ... and it is worth coming up with another solution. | Split into three sentences. | RED09 |
| 10 | Tautology (defining a thing through itself) | Big data is the study of systems in which the examined data are big. | Big data is a combination of data that can be mined for information and used in advanced analytics. | *manual* |

## 04 Pronoun errors
| # | Mistake | Error | Correction | ID |
|---|---|---|---|---|
| 1 | *we* when the paper has one author | We will consider two products ... | This section will consider two products ... | PRON01 |
| 2 | *you* | see 01.5 | see 01.5 | S05 |
| 3 | *I* for beliefs and opinions (not actions) | I believe this solution is the most cost-effective one. | This solution is the most cost-effective one. | PRON03 |

## 05 Wrong choice of vocabulary
| # | Mistake | Error | Correction | ID |
|---|---|---|---|---|
| 1 | *necessary* for *required* | The necessary data are difficult to obtain. | The required data are difficult to obtain. | VOC01 |
| 2 | *huge* | see 01.6 | see 01.6 | S06 |
| 3 | *very* | React is a very lightweight library. | React is an extremely lightweight library. | VOC03 |
| 4 | *like* | see 01.3 | see 01.3 | S03 |
| 5 | *bad* | The device performance is bad. | The device performance is substandard. | VOC05 |
| 6 | *good* | This design is good. | This design is effective. | VOC06 |

## 06 Transition errors
| # | Mistake | Error | Correction | ID |
|---|---|---|---|---|
| 1 | *Also* at a sentence start | Also, React Native provides complete access ... | Moreover (Furthermore, Additionally), React Native provides complete access ... | TRANS01 |

## 07 List errors
| # | Mistake | Error | Correction | ID |
|---|---|---|---|---|
| 1 | Long in-line lists | ... are as follows: developers of gas turbine engines, serial plants ..., large institutes. | A bulleted list, one item per line, `;` between items and `.` at the end | LIST01 |
| 2 | List introduced by an incomplete sentence | Potential consumers of the research results are: | Potential consumers of the research results are the following: | LIST02 |
| 3 | Bullets used to avoid constructing a paragraph | This technique uses three main features: - The first feature is ... | This technique uses three main features. The first feature is ... | *manual* |
| 4 | Non-parallel list items | an overview of the processes involved, problems that we encountered, and how they were solved | an overview of the processes involved, the problems encountered, and the solutions implemented | *manual* |
| 5 | Absent or wrong punctuation in a numbered or bulleted list | items ending in `,` | items ending in `;`, the last in `.` | LIST05 |

## 08 Issues with numbers and digits
| # | Mistake | Error | Correction | ID |
|---|---|---|---|---|
| 1 | Starting a sentence with a digit | 4 of them work in a company ... | Four of them work in a company ... | NUM01 |
| 2 | Digits for numbers below 11 | This approach has 3 techniques. This design was 10 times more efficient. | This approach has three techniques. This design was ten times more efficient. | NUM02 |
| 3 | Spelling out numbers written with units | The object was moving at three km/h. | The object was moving at 3 km/h. | NUM03 |
| 4 | Spelling out numbers over 10 | The research team sampled seven hundred people. | The research team sampled 700 people. | NUM04 |
| 5 | Tentative facts and figures | The student has collected about 100 examples. | The student has collected 110 examples. | NUM05 |

## 09 Miscellaneous errors
| # | Mistake | Error | Correction | ID |
|---|---|---|---|---|
| 1 | *data* as singular | This data was non-convincing. | These data were non-convincing. | MISC01 |
| 2 | Apostrophe with non-animated nouns | ... under the button's icon | ... under the button icon | MISC02 |
| 3 | Questions in place of statements | How can we address this problem? | Several ways exist to address this problem. | MISC03 |
| 4 | Gender bias | If a student goes to the store, he should be prepared ... | ... he/she / they should be prepared ... | MISC04 |

## Notes on interpretation
- Numbers: the guide's rule is words for 0 to 10 and digits above 10, except digits with units. Labels
  (Figure 3, Chapter 2, Step 1), ratios (1:1), and symbols are not counted as quantities.
- Research questions are questions by nature; keep them as questions and mark the line
  `% style-ignore: MISC03-QUESTION`.
- Heuristic rules (`info` severity) flag candidates; the guide's distance rules (subject within 3 words of
  its verb, within 5 words of the start) need a human check.
