"""Tests for scripts/thesis/style_lint.py.

Every case is taken from the Innopolis University "Academic Style Reminder"
(https://innopolis.university/en/writinghubhome/academicstylereminder/): the error example must
trigger the rule, and the corrected example must not.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "thesis"))
import style_lint  # noqa: E402

CFG = {"authors": 1, "max_words": 40}


def ids(text: str, **cfg) -> set[str]:
    return {f.rule for f in style_lint.lint_text(text + "\n", "t.tex", {**CFG, **cfg})}


# (rule id, text with the error, corrected text)
GUIDE_CASES = [
    ("S01-CONTRACTION", "This solution isn't the most effective one.", "This solution is not the most effective one."),
    ("S02-THERE-BE", "There are three ways to solve this problem.", "This problem has three solutions."),
    ("S03-LIKE", "The probability of generating the next decoder step can be formulated like this:",
     "The probability of generating the next decoder step can be formulated as follows:"),
    ("S03-LIKE", "Food is destroyed by rodents like rats, mice, and hamsters.",
     "Food is destroyed by rodents, such as rats, mice, and hamsters."),
    ("S04-AND-SO-ON", "The library gives access to the camera, file system, Bluetooth, and so on.",
     "The library gives access to the camera, file system, Bluetooth, etc."),
    ("S05-YOU", "We will consider two products about which you can find enough information on the Internet.",
     "This section will consider two products about which the Internet provides enough information."),
    ("S06-HUGE", "As a result, I get a huge amount of unneeded connections that I could not filter out.",
     "As a result, I get an enormous amount of unneeded connections that I could not filter out."),
    ("SUBJ01-DEMONSTRATIVE", "This seems to be a mistake.", "This tactics seems to be a mistake."),
    ("SUBJ03-GERUND-SUBJECT", "Eating uncooked horse meat can cause health problems with students.",
     "If students eat uncooked horse meat, they can have health problems."),
    ("SUBJ04-NOMINALIZATION", "Optimization of the workforce is a key goal of the company.",
     "The company primarily aims at optimizing the workforce."),
    ("SUBJ06-LATE-SUBJECT",
     "Although reasonable under certain unfortunate circumstances not provided in this paper for the sake of clarity, "
     "this solution should generally be avoided.",
     "This solution should be generally avoided."),
    ("SUBJ07-LONG-SUBJECT",
     "Searches for the ready-made datasets that could fit to the mathematical formulation of the problem were unsuccessful.",
     "Researchers failed to find the ready-made datasets that could fit to the mathematical formulation of the problem."),
    ("SUBJ08-EXPLETIVE-IT", "It is possible to retrieve data from different sources.",
     "Data can be retrieved from different sources."),
    ("SUBJ09-TRANSITION-SPLIT",
     "This solution, though reasonable under certain unfortunate circumstances, should generally be avoided.",
     "This solution should be generally avoided."),
    ("SUBJ10-PARENTHETICAL-SPLIT",
     "However, traditional numerical methods, due to a number of simplifications and assumptions, introduce an error "
     "in evaluating implemented design solutions.",
     "However, traditional numerical methods introduce an error in the evaluation of implemented design solutions "
     "due to several simplifications and assumptions."),
    ("RED01-PROCESS-OF", "The process of data generation is explained with the following plan:",
     "Data generation is explained with the following plan:"),
    ("RED02-PASSIVE-BY", "Food is destroyed by rodents.", "Rodents destroy food."),
    ("RED03-PURPOSE-FOR", "In this section, I explain the software tools used for model development.",
     "In this section, I explain the software tools used to develop models."),
    ("RED04-UTILIZE", "OR-Tools model utilize only the CPU.", "OR-Tools model use only the CPU."),
    ("RED05-IN-ORDER-TO", "In order to protect the system, a developer must provide a different solution.",
     "To protect the system, a developer must provide a different solution."),
    ("RED06-A-NUMBER-OF", "This problem has a number of solutions.", "This problem has several solutions."),
    ("RED08-OF-CONVERSION", "Users of the plugin rated plugin predictions from one to ten.",
     "The plugin users rated plugin predictions from one to ten."),
    ("RED08-OF-CONVERSION", "Confidentiality means protection of private information from unauthorized access.",
     "Confidentiality means protecting private information from unauthorized access."),
    ("RED09-LONG-SENTENCE",
     "To reach these goals, I decided to analyze the solutions available on the market to highlight the functionality "
     "that I want to see in my product, that functionality that can be adapted to my product, and functionality that "
     "looks ineffective and it is worth coming up with another solution.",
     "To reach these goals, I decided to analyze the solutions available on the market. I primarily focused on "
     "highlighting the functionality that I want to see in my product. Such functionality should be adaptable to my "
     "product, look ineffective, and deserve developing a different solution."),
    ("PRON01-WE", "We will consider two products that the Internet has enough information about.",
     "This section will consider two products that the Internet has enough information about."),
    ("PRON03-I-OPINION", "I believe this solution is the most cost-effective one.", "This solution is the most cost-effective one."),
    ("VOC01-NECESSARY", "The necessary data are difficult to obtain.", "The required data are difficult to obtain."),
    ("VOC03-VERY", "React is a very lightweight library.", "React is an extremely lightweight library."),
    ("VOC05-BAD", "The device performance is bad.", "The device performance is substandard."),
    ("VOC06-GOOD", "This design is good.", "This design is effective."),
    ("TRANS01-ALSO", "Also, React Native provides complete access to the device hardware.",
     "Moreover, React Native provides complete access to the device hardware."),
    ("NUM01-START-DIGIT", "4 of them work in a company for more than a year.", "Four of them work in a company for more than a year."),
    ("NUM02-DIGITS-BELOW-11", "This approach has 3 techniques.", "This approach has three techniques."),
    ("NUM02-DIGITS-BELOW-11", "This design was 10 times more efficient.", "This design was ten times more efficient."),
    ("NUM03-WORD-WITH-UNIT", "The object was moving at three km/h.", "The object was moving at 3 km/h."),
    ("NUM04-SPELLED-OVER-10", "The research team sampled seven hundred people about three issues.",
     "The research team sampled 700 people about three issues."),
    ("NUM05-TENTATIVE-FIGURE", "The student has collected about 100 examples.", "The student has collected 110 examples."),
    ("MISC01-DATA-SINGULAR", "This data was non-convincing.", "These data were non-convincing."),
    ("MISC02-APOSTROPHE", "I have chosen a simple dot right under the button\u2019s icon.",
     "I have chosen a simple dot right under the button icon."),
    ("MISC03-QUESTION", "How can we address this problem?", "Several ways exist to address this problem."),
    ("MISC04-GENDER", "If a student goes to the store, he should be prepared to get milk.",
     "If a student goes to the store, they should be prepared to get milk."),
]


@pytest.mark.parametrize("rule,bad,good", GUIDE_CASES, ids=[f"{c[0]}:{c[1][:28]}" for c in GUIDE_CASES])
def test_guide_example(rule: str, bad: str, good: str) -> None:
    assert rule in ids(bad), f"{rule} should fire on: {bad}"
    assert rule not in ids(good), f"{rule} should not fire on: {good}"


def test_he_slash_she_is_accepted() -> None:
    assert "MISC04-GENDER" not in ids("If a student goes to the store, he/she should be prepared to get milk.")


# --- lists (LaTeX environments) ---------------------------------------------------------

LIST_BAD_INTRO = r"""Potential consumers of the research results are:
\begin{itemize}
  \item developers of gas turbine engines;
  \item large air hubs.
\end{itemize}
"""
LIST_GOOD_INTRO = LIST_BAD_INTRO.replace("results are:", "results are the following:")


def test_list_introduced_by_incomplete_sentence() -> None:
    assert "LIST02-INCOMPLETE-INTRO" in ids(LIST_BAD_INTRO)
    assert "LIST02-INCOMPLETE-INTRO" not in ids(LIST_GOOD_INTRO)


LIST_BAD_PUNCT = r"""The scenario provides the following contributors:
\begin{enumerate}
  \item implementation of capacitor power factor correction,
  \item presence of nonlinear load,
  \item tuning of the power line.
\end{enumerate}
"""
LIST_GOOD_PUNCT = LIST_BAD_PUNCT.replace("correction,", "correction;").replace("load,", "load;")


def test_list_punctuation() -> None:
    assert "LIST05-PUNCTUATION" in ids(LIST_BAD_PUNCT)
    assert "LIST05-PUNCTUATION" not in ids(LIST_GOOD_PUNCT)


def test_long_inline_list() -> None:
    bad = ("Potential consumers of the research results are as follows: developers of gas turbine engines, serial plants, "
           "large air hubs, developers of helicopters, large institutes.")
    assert "LIST01-INLINE-LIST" in ids(bad)


# --- LaTeX handling ---------------------------------------------------------------------

def test_math_citations_and_comments_are_not_prose() -> None:
    src = r"""The cost $S_i$ is huge when we use it~\cite{williams2018tro}. % we say you here
\begin{equation} x = you + we \end{equation}
"""
    found = ids(src)
    assert "S06-HUGE" in found and "PRON01-WE" in found
    # words inside the comment and the equation must not be reported
    findings = style_lint.lint_text(src, "t.tex", CFG)
    assert all(f.line == 1 for f in findings if f.rule in {"S05-YOU", "PRON01-WE"})


def test_line_and_column_are_reported() -> None:
    f = [x for x in style_lint.lint_text("First line.\n\nIt's wrong.\n", "t.tex", CFG) if x.rule == "S01-CONTRACTION"]
    assert (f[0].line, f[0].col) == (3, 1)


def test_inline_suppression() -> None:
    assert "S06-HUGE" not in ids("This is huge. % style-ignore: S06-HUGE")
    assert "S06-HUGE" in ids("This is huge. % style-ignore: S03-LIKE")
    assert "S06-HUGE" not in ids("% style-off\nThis is huge.\n% style-on\n")


def test_sentence_split_does_not_break_on_abbreviations() -> None:
    sentences = [s for _, s in style_lint.split_sentences("Results are shown in Fig. 3 and, e.g. the other case. Next one.")]
    assert len(sentences) == 2


def test_citation_and_unit_spacing() -> None:
    assert "L01-CITE-SPACING" in ids(r"MPPI is sampling based \cite{a}.")
    assert "L01-CITE-SPACING" not in ids(r"MPPI is sampling based~\cite{a}.")
    assert "L03-UNIT-SPACING" in ids("The period is 20 ms.")
    assert "L03-UNIT-SPACING" not in ids(r"The period is 20~ms.")
    assert "L02-REF-SPACING" in ids(r"See Chapter \ref{chap:lr}.")
    assert "L05-HARDCODED-NUMBER" in ids("See Table 2 for details.")


def test_acronyms_must_be_defined_before_use() -> None:
    assert "X-ACRONYM" in ids("MPPI plans by sampling.")
    assert "X-ACRONYM" not in ids("Model Predictive Path Integral (MPPI) plans by sampling. MPPI is simple.")
    assert "X-ACRONYM" not in ids("The CPU is fast.")


def test_referential_it_is_not_an_expletive() -> None:
    assert "SUBJ08-EXPLETIVE-IT" not in ids("It was shown on a quadruped with a payload.")
    assert "SUBJ08-EXPLETIVE-IT" in ids("It is important that the model is accurate.")


def test_ratio_is_not_a_small_number() -> None:
    assert "NUM02-DIGITS-BELOW-11" not in ids("The belt has a 1:1 ratio and 14-bit encoders.")


def test_research_question_lists_are_exempt() -> None:
    src = (
        "The work answers two research questions:\n\\begin{enumerate}\n"
        "  \\item Can the controller run within the control period?\n"
        "  \\item Does the update improve the success rate?\n\\end{enumerate}\n"
    )
    found = ids(src)
    assert "MISC03-QUESTION" not in found and "LIST05-PUNCTUATION" not in found


def test_bibliography_environment_is_ignored() -> None:
    src = "\\begin{thebibliography}{9}\n\\bibitem{a} M. Spong, vol. 6, pp. 49--55, 1995.\n\\end{thebibliography}\n"
    assert ids(src) == set()


def test_single_author_setting_can_be_changed() -> None:
    assert "PRON01-WE" in ids("We propose a method.")
    assert "PRON01-WE" not in ids("We propose a method.", authors=2)


def test_clean_paragraph_has_no_warnings() -> None:
    clean = (
        "Model predictive path integral (MPPI) control plans by simulating sampled control sequences~\\cite{a}. "
        "The controller applies the first control of the weighted average and repeats the procedure at the next step."
    )
    findings = [f for f in style_lint.lint_text(clean, "t.tex", CFG) if f.severity != "info"]
    assert findings == []
