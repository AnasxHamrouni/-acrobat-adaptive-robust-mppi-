#!/usr/bin/env python3
"""Style linter for thesis LaTeX sources.

Encodes the Innopolis University "Academic Style Reminder" (nine groups of typical mistakes) as
machine-checkable rules, plus a few rules for top-tier academic prose and LaTeX hygiene.
It is a safety net, not a grammar checker: a clean run does not prove good writing, and every
finding needs a human decision. Rules whose ID starts with S, SUBJ, RED, PRON, VOC, TRANS, LIST,
NUM, or MISC come from the university guide; X and L rules are additions.

usage:
  python3 scripts/thesis/style_lint.py [PATH ...]        default: thesis/chapters
  python3 scripts/thesis/style_lint.py --list-rules
  python3 scripts/thesis/style_lint.py thesis/chapters --min-severity info   (show heuristics too)

Suppress a finding on one line with a comment:   ... text ...   % style-ignore: S03-LIKE
Suppress a block:                                % style-off   ...   % style-on
Output lines are  path:line:col: severity [ID] message  (VS Code problem-matcher format).
"""

from __future__ import annotations

import argparse
import bisect
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CONFIG_FILE = Path(__file__).resolve().parent / "style_config.json"
SEVERITY = {"info": 0, "warning": 1, "error": 2}
PH = "\u00a4"  # placeholder for math, citations, and references inside prose
PB = "\u00b6"  # sentence boundary marker (headings, items, environments)

DEFAULT_CONFIG = {
    "authors": 1,  # single-author thesis: "we" is an error (Innopolis guide, pronoun errors)
    "max_words": 40,  # sentence length that triggers RED09 (error at 1.5x)
    "disabled_rules": [],
    "acronym_allowlist": [
        "PDF", "CPU", "GPU", "USB", "IEEE", "ACM", "LaTeX", "PhD", "BS", "MS", "DOI", "URL", "RAM",
        "HTML", "PC", "UK", "USA", "EU", "ID", "SI", "ROS", "API", "GUI", "TODO",
    ],
}


@dataclass
class Finding:
    path: str
    line: int
    col: int
    severity: str
    rule: str
    message: str
    excerpt: str = ""

    def text(self) -> str:
        tail = f' -- "{self.excerpt}"' if self.excerpt else ""
        return f"{self.path}:{self.line}:{self.col}: {self.severity} [{self.rule}] {self.message}{tail}"


@dataclass
class Rule:
    id: str
    severity: str
    group: str
    message: str
    pattern: str = ""
    flags: int = re.IGNORECASE
    start_only: bool = False
    check: object = None  # optional callable(sentence, config) -> list[(offset, length, message|None)]
    only_if: object = None  # optional callable(config) -> bool
    regex: re.Pattern | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if self.pattern:
            self.regex = re.compile(self.pattern, self.flags)


# --------------------------------------------------------------------------------------
# LaTeX -> prose (same length as the source, so offsets map back to line and column)
# --------------------------------------------------------------------------------------

def _blank(m: re.Match, ch: str = " ") -> str:
    return "".join(c if c == "\n" else ch for c in m.group(0))


def _lead(m: re.Match, ch: str) -> str:
    out = _blank(m)
    return ch + out[1:]


def _mask_comments(text: str) -> str:
    return re.sub(r"(?<!\\)%[^\n]*", _blank, text)


_MATH_ENVS = r"(?:equation|align|gather|multline|eqnarray|displaymath|math|flalign)\*?"
_BLANK_ENVS = r"(?:verbatim\*?|lstlisting|minted|comment|tikzpicture|tabular\*?|array|thebibliography)"
_TEXT_WRAPPERS = (
    r"textbf|textit|emph|texttt|textsc|underline|textrm|textsf|mbox|text|textnormal|enquote|"
    r"footnote|footnotetext"
)
_BULK_COMMANDS = (
    r"includegraphics|input|include|bibliography|bibliographystyle|graphicspath|usepackage|documentclass|"
    r"setcounter|addtocounter|vspace\*?|hspace\*?|label|zlabel|index|url|newcommand|renewcommand|"
    r"providecommand|DeclareMathOperator|captionsetup|hypersetup|printbibliography|includepdf|pagestyle|"
    r"thispagestyle|chaptermark|sectionmark|setlength|newtheorem|DeclareCaptionLabelSeparator|"
    r"newenvironment|newlist|setlist|lstset|bibitem|nocite"
)


def to_prose(text: str) -> str:
    t = _mask_comments(text)
    t = re.sub(rf"\\begin\{{({_BLANK_ENVS})\}}.*?\\end\{{\1\}}", _blank, t, flags=re.S)
    t = re.sub(rf"\\begin\{{({_MATH_ENVS})\}}.*?\\end\{{\1\}}", lambda m: _blank(m, PH), t, flags=re.S)
    t = re.sub(r"\$\$.*?\$\$", lambda m: _blank(m, PH), t, flags=re.S)
    t = re.sub(r"\\\[.*?\\\]", lambda m: _blank(m, PH), t, flags=re.S)
    t = re.sub(r"(?<!\\)\$(?:[^$\\]|\\.)*\$", lambda m: _blank(m, PH), t)
    t = re.sub(r"\\\(.*?\\\)", lambda m: _blank(m, PH), t, flags=re.S)
    t = re.sub(r"\\(?:auto|paren|text|foot|smart|super)?cite[a-zA-Z]*\*?(?:\[[^\]]*\])*\{[^}]*\}",
               lambda m: _blank(m, PH), t)
    t = re.sub(r"\\(?:eqref|autoref|cref|Cref|pageref|nameref|ref|pic|tab)\{[^}]*\}", lambda m: _blank(m, PH), t)
    t = re.sub(rf"\\(?:{_BULK_COMMANDS})\*?(?:\[[^\]]*\])*(?:\{{[^{{}}]*\}})*", _blank, t)
    t = re.sub(r"\\href\{[^}]*\}", _blank, t)
    t = re.sub(
        r"\\(?:chapter|section|subsection|subsubsection|paragraph|subparagraph)\*?(?:\[[^\]]*\])?"
        r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}",
        lambda m: _lead(m, PB), t)
    t = re.sub(r"\\item(?:\[[^\]]*\])?", lambda m: _lead(m, PB), t)
    t = re.sub(r"\\caption(?:\[[^\]]*\])?\{", lambda m: _lead(m, PB), t)
    t = re.sub(r"\\(?:begin|end)\{[^}]*\}(?:\[[^\]]*\])?", lambda m: _lead(m, PB), t)
    t = re.sub(rf"\\(?:{_TEXT_WRAPPERS})\*?\{{", _blank, t)
    t = re.sub(r"\\[A-Za-z@]+\*?", _blank, t)
    t = re.sub(r"\\[^A-Za-z\s]", _blank, t)
    t = t.replace("{", " ").replace("}", " ").replace("~", " ")
    return t


def suppressions(text: str) -> tuple[dict[int, set[str]], list[tuple[int, int]]]:
    """Line-level and block-level style-ignore directives from the comments of the source."""
    per_line: dict[int, set[str]] = {}
    blocks: list[tuple[int, int]] = []
    open_at: int | None = None
    for no, line in enumerate(text.splitlines(), start=1):
        m = re.search(r"(?<!\\)%.*?style-(ignore|off|on)(?::\s*([A-Za-z0-9,\- ]+))?", line)
        if not m:
            continue
        kind = m.group(1)
        if kind == "ignore":
            ids = {s.strip().upper() for s in (m.group(2) or "*").split(",") if s.strip()}
            per_line[no] = ids or {"*"}
        elif kind == "off":
            open_at = no
        elif kind == "on" and open_at is not None:
            blocks.append((open_at, no))
            open_at = None
    if open_at is not None:
        blocks.append((open_at, 10**9))
    return per_line, blocks


# --------------------------------------------------------------------------------------
# Sentence splitting
# --------------------------------------------------------------------------------------

_ABBREV = re.compile(
    r"(?:\b(?:e\.g|i\.e|et al|cf|vs|Fig|Figs|Eq|Eqs|Tab|Sec|Ref|Refs|Dr|Prof|No|approx|resp|ca|pp|vol|Ch|Chap)\.|\b[A-Z]\.)$"
)


def split_sentences(prose: str) -> list[tuple[int, str]]:
    cuts = [0]
    for m in re.finditer(rf"[.!?]+|{PB}|\n[ \t]*\n", prose):
        tok = m.group(0)
        if tok[0] in ".!?":
            if _ABBREV.search(prose[max(0, m.start() - 8): m.end()]):
                continue
            after = prose[m.end(): m.end() + 3]
            if after and not (after[0].isspace() and re.match(r"\s+[A-Z" + PH + r"\"'(\[]", prose[m.end(): m.end() + 4])):
                if after.strip():
                    continue
            cuts.append(m.end())
        elif tok == PB:
            cuts.append(m.start())
            cuts.append(m.end())
        else:
            cuts.append(m.start())
            cuts.append(m.end())
    cuts.append(len(prose))
    out = []
    cuts = sorted(set(cuts))
    for a, b in zip(cuts, cuts[1:]):
        seg = prose[a:b]
        stripped = seg.strip(" \t\r\n" + PB)
        if len(stripped) < 2:
            continue
        lead = len(seg) - len(seg.lstrip(" \t\r\n" + PB))
        out.append((a + lead, " ".join(stripped.split()) if "\n" not in stripped else stripped))
    return out


# --------------------------------------------------------------------------------------
# Rules
# --------------------------------------------------------------------------------------

UNITS = r"(?:%|°|ms|µs|Hz|kHz|MHz|GHz|kg|mg|g|km/h|m/s|km|cm|mm|nm|m|s|V|mV|mA|A|kW|W|Nm|N|rad|deg|dB|bit|bits|B|kB|MB|GB|px|DOF|DoF|rpm|fps)"
LABELS = (
    r"(?:Fig\.|Figs\.|Figure|Table|Tab\.|Chapter|Section|Sec\.|Eq\.|Eqs\.|Equation|Algorithm|Appendix|Step|Case|"
    r"Stage|Phase|Trial|Run|Experiment|Scenario|Condition|Group|Part|Task|Test|Example|Iteration|Epoch|Version|"
    r"Level|Mode|State|Axis|Joint|Link|page|pp\.|No\.|vol\.|RQ|H)"
)
SPELLED_SMALL = r"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten)"
GERUND_OK = {
    "according", "following", "regarding", "concerning", "during", "including", "considering", "assuming",
    "depending", "given", "excluding", "pending", "nothing", "something", "everything", "anything", "morning",
    "evening", "building", "ceiling", "string", "thing", "spring", "king", "ring", "wing",
}
SUBORDINATORS = {
    "although", "while", "whereas", "because", "since", "if", "when", "unless", "despite", "in", "for", "with",
    "by", "on", "under", "given", "after", "before", "during", "through", "as", "though", "even",
}
ANIMATE = {
    "it", "that", "there", "here", "what", "who", "let", "he", "she", "one", "everyone", "someone", "anyone",
    "user", "student", "author", "person", "people", "operator", "researcher", "supervisor", "teacher", "human",
    "driver", "pilot", "patient", "surgeon", "men", "women", "children", "man", "woman", "child",
}


def _words(s: str) -> list[str]:
    return re.findall(rf"{PH}+|[A-Za-z0-9][\w'\u2019\-]*", s)


def check_long_sentence(s: str, cfg: dict) -> list[tuple[int, int, str | None]]:
    n = len(_words(s))
    limit = cfg["max_words"]
    if n > limit * 1.5:
        return [(0, min(len(s), 60), f"sentence has {n} words (limit {limit}); split it")]
    if n > limit:
        return [(0, min(len(s), 60), f"sentence has {n} words (limit {limit}); consider splitting")]
    return []


def check_gerund_subject(s: str, cfg: dict) -> list[tuple[int, int, str | None]]:
    m = re.match(r"([A-Z][a-z]+ing)\b", s)
    if not m or m.group(1).lower() in GERUND_OK:
        return []
    head = " ".join(s.split()[:10])
    if "," in head:
        return []
    return [(0, len(m.group(1)), None)]


def check_late_subject(s: str, cfg: dict) -> list[tuple[int, int, str | None]]:
    first = s.split(None, 1)[0].lower().strip(",") if s.strip() else ""
    if first not in SUBORDINATORS or "," not in s:
        return []
    before = s.split(",", 1)[0]
    if len(_words(before)) > 8:
        return [(0, min(len(before), 50), None)]
    return []


def check_small_digits(s: str, cfg: dict) -> list[tuple[int, int, str | None]]:
    out = []
    for m in re.finditer(r"(?<![\w.\-/:\u00a4])(10|[0-9])(?![\w.\-/:%\u00a4\u00b0)\]])", s):
        before = s[max(0, m.start() - 16): m.start()]
        if re.search(LABELS + r"\s*\(?\s*$", before):
            continue
        if re.match(rf"\s*{UNITS}(?![A-Za-z])", s[m.end():]):
            continue
        out.append((m.start(), len(m.group(1)), None))
    return out


def check_acronym_placeholder(s: str, cfg: dict) -> list:
    return []


RULES: list[Rule] = [
    # 01 Spoken English ------------------------------------------------------------
    Rule("S01-CONTRACTION", "error", "Spoken English", "Contraction; write the full form",
         r"\b(?:\w+n['\u2019]t|(?:it|that|there|here|what|who|let|he|she)['\u2019]s|(?:I|you|we|they)['\u2019](?:m|re|ve|ll|d))\b"),
    Rule("S02-THERE-BE", "warning", "Spoken English / Subject errors",
         "'There is/are' is spoken style and an empty subject; make the real subject the sentence subject",
         r"\bthere\s+(?:is|are|was|were|exists?)\b"),
    Rule("S03-LIKE", "warning", "Spoken English / Vocabulary",
         "'like' is spoken; use 'such as' for examples or 'as follows' for an explanation", r"\blike\b"),
    Rule("S04-AND-SO-ON", "warning", "Spoken English / Redundancy", "Use 'etc.' instead of 'and so on'",
         r"\band so (?:on|forth)\b|\band the like\b"),
    Rule("S05-YOU", "error", "Spoken English / Pronouns",
         "Do not address the reader as 'you'; use 'the user', 'the designer', or an impersonal subject",
         r"\byou(?:r|rs|rself|rselves)?\b"),
    Rule("S06-HUGE", "warning", "Spoken English / Vocabulary", "Replace 'huge' with 'enormous' or a number", r"\bhuge\b"),
    # 02 Subject errors ------------------------------------------------------------
    Rule("SUBJ01-DEMONSTRATIVE", "warning", "Subject errors",
         "Isolated demonstrative as subject; add a noun ('This approach ...')",
         r"(?-i:(?:This|That|These|Those))\s+(?:is|are|was|were|has|have|had|can|could|will|would|may|might|must|should|"
         r"does|do|did|seems?|means?|shows?|showed|implies|imply|makes?|made|allows?|leads?|led|results?|requires?|"
         r"provides?|causes?|suggests?|indicates?|enables?|helps?|ensures?|reduces?|increases?|explains?|gives?|gave|"
         r"yields?|represents?|remains?|becomes?|became|occurs?|introduces?|limits?|applies|apply)\b",
         flags=0, start_only=True),
    Rule("SUBJ03-GERUND-SUBJECT", "info", "Subject errors",
         "Gerund phrase as subject; use a clause with a concrete subject", check=check_gerund_subject),
    Rule("SUBJ04-NOMINALIZATION", "info", "Subject errors",
         "Nominalization + BE; use a verb ('The company aims at optimizing ...')",
         r"(?:The\s+)?\w+(?:tion|sion|ment|ance|ence|ity)\s+of\s+[^,;.]{1,60}?\s+(?:is|are|was|were)\b", start_only=True),
    Rule("SUBJ06-LATE-SUBJECT", "info", "Subject errors",
         "Subject starts late; put it within the first five words", check=check_late_subject),
    Rule("SUBJ07-LONG-SUBJECT", "info", "Subject errors",
         "Long subject with a modifying clause; make the subject short and the actor explicit",
         r"(?:The\s+|A\s+|An\s+)?[\w\-]+(?:\s+[\w\-]+){1,7}\s+(?:that|which)\s+[\w\-]+(?:\s+[\w\-]+){3,}\s+(?:is|are|was|were)\b",
         start_only=True),
    Rule("SUBJ08-EXPLETIVE-IT", "warning", "Subject errors",
         "Empty subject 'It is ...'; name the real subject",
         r"It\s+(?:is|was|seems|appears|remains|has been|can be|may be)\s+(?:\w+\s+){0,2}?"
         r"(?:possible|important|necessary|clear|obvious|evident|known|likely|difficult|easy|worth|noted|shown|argued|"
         r"believed|expected|assumed|essential|common|interesting|reasonable|impossible|unlikely|desirable|natural)"
         r"\s+(?:that|to|whether|how|for)\b",
         flags=0, start_only=True),
    Rule("SUBJ09-TRANSITION-SPLIT", "info", "Subject errors",
         "Transitional phrase between subject and verb; start a new sentence instead",
         r"\w+(?:\s+\w+){0,5},\s+(?:though|although|however|therefore|thus|moreover|furthermore|nevertheless|hence|"
         r"consequently|nonetheless)\b[^,.;]*,", start_only=True),
    Rule("SUBJ10-PARENTHETICAL-SPLIT", "info", "Subject errors",
         "Parenthetical expression between subject and verb; move it to the end of the sentence",
         r"(?:(?:However|Moreover|Furthermore|Thus|Therefore|Hence|Finally|Additionally),\s+)?\w+(?:\s+\w+){1,5},\s+"
         r"(?:due to|because of|owing to|according to|depending on|based on|in contrast to|in addition to|despite|"
         r"thanks to)\b[^,;.]{3,120},", start_only=True),
    # 03 Redundancies and wordiness -------------------------------------------------
    Rule("RED01-PROCESS-OF", "warning", "Redundancy", "Drop 'the process of'; name the activity directly",
         r"\b(?:the\s+)?process\s+of\b"),
    Rule("RED02-PASSIVE-BY", "info", "Redundancy", "Passive with an agent; prefer the active voice",
         r"\b(?:is|are|was|were|been|being)\s+(?:\w+ly\s+)?(?!(?:given|defined|described|determined|denoted|governed|"
         r"parameteri[sz]ed|represented|specified|bounded|characteri[sz]ed|expressed|model(?:l)?ed)\b)"
         r"(?:\w+ed|made|built|done|taken|shown|known|seen|written|chosen|driven|held|found|set|run|put|drawn|led|"
         r"kept|sent|met|paid|read)\s+by\b"),
    Rule("RED03-PURPOSE-FOR", "info", "Redundancy", "Express purpose with 'to + verb' instead of 'for + noun/gerund'",
         r"\b(?:used|needed|required|designed|developed|built|employed|applied|chosen|selected|introduced|proposed|"
         r"intended)\s+for\s+(?:the\s+|a\s+|an\s+)?\w+"),
    Rule("RED04-UTILIZE", "error", "Redundancy", "Use 'use' instead of 'utilize'", r"\butili[sz](?:e|es|ed|ing)\b"),
    Rule("RED05-IN-ORDER-TO", "error", "Redundancy", "Use 'to' instead of 'in order to'", r"\bin order to\b"),
    Rule("RED06-A-NUMBER-OF", "warning", "Redundancy", "Replace 'a number of' with 'several', 'many', or the number",
         r"\ba number of\b"),
    Rule("RED08-OF-CONVERSION", "info", "Redundancy",
         "'of' can be avoided by conversion or a gerund ('the plugin users', 'protecting information')",
         r"\b(?:means|involves|requires|allows|enables|includes)\s+(?:the\s+)?\w+(?:tion|sion|ment|ance)\s+of\b|"
         r"^(?:The\s+)?(?:users|designers|developers|programmers|researchers|operators|owners)\s+of\b"),
    Rule("RED09-LONG-SENTENCE", "warning", "Redundancy", "Long sentence", check=check_long_sentence),
    # 04 Pronoun errors -------------------------------------------------------------
    Rule("PRON01-WE", "error", "Pronoun errors",
         "Single-author thesis: avoid 'we/our'; use 'this thesis', 'the author', an impersonal subject, or 'I' for actions",
         r"\b(?:we|our|ours|ourselves)\b|(?-i:\bus\b)", only_if=lambda cfg: cfg["authors"] == 1),
    Rule("PRON03-I-OPINION", "warning", "Pronoun errors",
         "'I' is for actions, not beliefs; state the claim and its evidence",
         r"\bI\s+(?:believe|think|feel|guess|suppose|argue|am sure|am convinced)\b|\bin my (?:opinion|view)\b", flags=0),
    # 05 Vocabulary ------------------------------------------------------------------
    Rule("VOC01-NECESSARY", "info", "Vocabulary", "'required' is usually meant instead of 'necessary'", r"\bnecessary\b"),
    Rule("VOC03-VERY", "warning", "Vocabulary", "Replace 'very + adjective' with a stronger adjective ('extremely') or delete it",
         r"\bvery\b"),
    Rule("VOC05-BAD", "warning", "Vocabulary", "Replace 'bad' ('substandard', 'inadequate') or give the measured value", r"\bbad\b"),
    Rule("VOC06-GOOD", "warning", "Vocabulary", "Replace 'good' ('effective', 'accurate', 'adequate') or give the measured value",
         r"\bgood\b"),
    Rule("X-INFORMAL", "warning", "Vocabulary (addition)", "Informal wording",
         r"\b(?:a lot of|lots of|kind of|sort of|stuff|nice|awesome|cool|basically|actually|really)\b"),
    # 06 Transition errors -----------------------------------------------------------
    Rule("TRANS01-ALSO", "warning", "Transition errors", "Start with 'Moreover', 'Furthermore', or 'Additionally' instead of 'Also'",
         r"Also\b", flags=0, start_only=True),
    Rule("X-SPOKEN-STARTER", "warning", "Transition errors (addition)",
         "Spoken connective at the start of a sentence; use 'However', 'Therefore', 'Moreover'",
         r"(?:And|But|So|Anyway|Well)\b", flags=0, start_only=True),
    # 07 List errors -----------------------------------------------------------------
    Rule("LIST01-INLINE-LIST", "info", "List errors", "Long in-line list; use a bulleted list",
         r"[^:.;]{0,100}:[^:.;]*(?:,[^,:.;]*){4,}"),
    # 08 Numbers ---------------------------------------------------------------------
    Rule("NUM01-START-DIGIT", "error", "Numbers", "Do not start a sentence with a digit; spell the number or rephrase",
         r"\d", start_only=True),
    Rule("NUM02-DIGITS-BELOW-11", "warning", "Numbers",
         "Spell out numbers below 11 (digits only with units, labels, and symbols)", check=check_small_digits),
    Rule("NUM03-WORD-WITH-UNIT", "warning", "Numbers", "Write numbers with units as digits ('3 km/h')",
         rf"\b{SPELLED_SMALL}\s+{UNITS}(?![A-Za-z])", flags=re.IGNORECASE),
    Rule("NUM04-SPELLED-OVER-10", "warning", "Numbers", "Write numbers above 10 as digits",
         r"\b(?:eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|"
         r"sixty|seventy|eighty|ninety|hundred|thousand|million|billion)\b"),
    Rule("NUM05-TENTATIVE-FIGURE", "info", "Numbers", "Give the exact figure, or state the uncertainty explicitly",
         r"\b(?:about|approximately|around|roughly|nearly|almost|circa)\s+\d"),
    # 09 Miscellaneous ---------------------------------------------------------------
    Rule("MISC01-DATA-SINGULAR", "error", "Miscellaneous", "'Data' is plural: 'these data', 'data are'",
         r"\b(?:this|that)\s+data\b|\bdata\s+(?:is|was|has|shows|does|says|contains|reveals|suggests|indicates)\b"),
    Rule("MISC02-APOSTROPHE", "info", "Miscellaneous", "Avoid 's with inanimate nouns ('the button icon')",
         r"\b[a-z]{2,}['\u2019]s\b", flags=0),
    Rule("MISC03-QUESTION", "warning", "Miscellaneous",
         "Use a statement instead of a question (research questions are the exception: add % style-ignore: MISC03-QUESTION)",
         r".*\?$", flags=re.S),
    Rule("MISC04-GENDER", "warning", "Miscellaneous", "Use 'they', 'he/she', or a plural subject",
         r"(?<![/\w])(?:he|his|him|himself|she|hers?|herself)(?![/\w])"),
    # Additions for top-tier academic prose -----------------------------------------
    Rule("X-OVERCLAIM", "warning", "Top-tier prose (addition)", "Unsupported absolute or emphasis; show evidence or remove",
         r"\b(?:clearly|obviously|undoubtedly|certainly|of course|needless to say|it is well known|evidently|"
         r"revolutionary|groundbreaking|game-changing|breakthrough|first-ever)\b"),
    Rule("X-PRIORITY-CLAIM", "info", "Top-tier prose (addition)",
         "Priority claim ('first', 'to the best of my knowledge'); state the search that supports it",
         r"\bthe first (?:to|work|paper|study|method|approach|thesis|time)\b|\bto the best of (?:my|our) knowledge\b"),
    Rule("X-CLICHE-OPENER", "warning", "Top-tier prose (addition)",
         "Cliche opener; start with a concrete, cited statement of the problem",
         r"(?:In recent years|Nowadays|Recently|With the (?:rapid )?(?:development|advance|advancement|growth)s? of|"
         r"As (?:we|everyone) (?:all )?know|It is well known that|Since the dawn of|Throughout history|In today'?s world)\b",
         flags=re.IGNORECASE, start_only=True),
    Rule("X-THIS-PAPER", "warning", "Top-tier prose (addition)", "In a thesis write 'this thesis' or 'this chapter'",
         r"\b(?:this|the present) paper\b"),
    Rule("X-CITE-AS-SUBJECT", "info", "Top-tier prose (addition)", "Name the authors ('Smith et al. [3] showed ...') instead of a bare citation",
         rf"{PH}+\s+(?:is|are|was|were|shows?|showed|proposes?|proposed|presents?|presented|introduces?|introduced|"
         rf"reports?|reported|describes?|described|demonstrates?|demonstrated|uses?|used|develops?|developed)\b",
         start_only=True),
]
RULES_BY_ID = {r.id: r for r in RULES}

# LaTeX hygiene rules run on the source with comments masked (citations and references visible).
HYGIENE: list[tuple[str, str, str, str, int]] = [
    ("L01-CITE-SPACING", "warning", "Use a non-breaking space before a citation: word~\\cite{key}",
     r"(?<=\S)[ \t]+\\(?:cite|parencite|textcite|autocite)\b|(?<=[A-Za-z0-9.,;])\\(?:cite|parencite|textcite|autocite)\b", 0),
    ("L02-REF-SPACING", "warning", "Use a non-breaking space between a label word and \\ref: Chapter~\\ref{...}",
     r"\b(?:Fig\.|Figs\.|Figure|Table|Tab\.|Chapter|Section|Sec\.|Eq\.|Eqs\.|Equation|Algorithm|Appendix)[ \t]+\\(?:ref|eqref|autoref|cref)\b", 0),
    ("L03-UNIT-SPACING", "warning", "Use ~ between a number and its unit: 20~ms",
     rf"\b\d+(?:\.\d+)?[ \t]+{UNITS}(?![A-Za-z])", 0),
    ("L05-HARDCODED-NUMBER", "warning", "Do not type figure/table/section numbers; use \\label and \\ref",
     r"\b(?:Figure|Fig\.|Table|Tab\.|Section|Sec\.|Chapter|Equation|Eq\.)[ \t]*~?[ \t]*\d+", 0),
]
PROSE_HYGIENE: list[tuple[str, str, str, str]] = [
    ("L06-STRAIGHT-QUOTES", "warning", "Use \\enquote{...} (csquotes is loaded) instead of straight quotes", r'(?<![\\\w])"[^"\n]{1,200}"'),
    ("L07-SPACED-HYPHEN", "info", "Use an en dash ( -- ) or em dash (---) instead of a spaced hyphen", r"\s-\s"),
]


# --------------------------------------------------------------------------------------
# Linting
# --------------------------------------------------------------------------------------

def _locator(text: str):
    starts = [0] + [m.end() for m in re.finditer("\n", text)]

    def locate(offset: int) -> tuple[int, int]:
        line = bisect.bisect_right(starts, offset) - 1
        return line + 1, offset - starts[line] + 1

    return locate


def _acronym_defs(prose: str) -> dict[str, int]:
    defs: dict[str, int] = {}
    for m in re.finditer(r"[A-Za-z][\w\-]*(?:\s+[\w\-]+){1,9}\s*\(([A-Za-z][A-Za-z0-9\-]{1,9})\)", prose):
        defs.setdefault(m.group(1), m.start(1))
    for m in re.finditer(r"\b([A-Za-z][A-Za-z0-9\-]{1,9})\s*\(([A-Za-z][^)]{5,90})\)", prose):
        defs.setdefault(m.group(1), m.start(1))
    return defs


_ACRONYM = re.compile(r"\b(?=[A-Za-z0-9]*[A-Z][A-Za-z0-9]*[A-Z])[A-Za-z][A-Za-z0-9]{1,8}\b")
LIST_ENV = re.compile(r"\\begin\{(itemize|enumerate|description|compactitem|compactenum)\}(.*?)\\end\{\1\}", re.S)
INCOMPLETE_LAST = {
    "are", "is", "include", "includes", "including", "comprise", "comprises", "consist", "consists", "of", "by",
    "to", "with", "for", "as", "in", "on", "from", "that", "which", "where", "when", "if", "the", "a", "an", "and", "or",
}


def lint_text(text: str, path: str = "<string>", config: dict | None = None,
              acronym_state: dict | None = None) -> list[Finding]:
    cfg = {**DEFAULT_CONFIG, **(config or {})}
    disabled = {r.upper() for r in cfg["disabled_rules"]}
    locate = _locator(text)
    prose = to_prose(text)
    per_line, blocks = suppressions(text)
    light = _mask_comments(text)
    findings: list[Finding] = []

    # Research questions are legitimately questions: exempt lists introduced by a sentence about "questions".
    question_spans = [
        (m.start(), m.end()) for m in LIST_ENV.finditer(light)
        if "question" in prose[max(0, m.start() - 300): m.start()].lower()
    ]

    def add(offset: int, length: int, rule_id: str, severity: str, message: str, source: str) -> None:
        if rule_id in disabled:
            return
        if rule_id == "MISC03-QUESTION" and any(a <= offset < b for a, b in question_spans):
            return
        line, col = locate(offset)
        ids = per_line.get(line, set())
        if "*" in ids or rule_id in ids or any(a <= line <= b for a, b in blocks):
            return
        raw = " ".join(source[offset: offset + max(length, 1)].split())[:70]
        findings.append(Finding(path, line, col, severity, rule_id, message, raw))

    for start, sent in split_sentences(prose):
        for rule in RULES:
            if rule.id in disabled or (rule.only_if and not rule.only_if(cfg)):
                continue
            if rule.check:
                for off, length, msg in rule.check(sent, cfg):  # type: ignore[operator]
                    add(start + off, length, rule.id, rule.severity if rule.id != "RED09-LONG-SENTENCE"
                        or len(_words(sent)) <= cfg["max_words"] * 1.5 else "error", msg or rule.message, prose)
                continue
            matches = [rule.regex.match(sent)] if rule.start_only else list(rule.regex.finditer(sent))  # type: ignore[union-attr]
            for m in matches:
                if m:
                    add(start + m.start(), m.end() - m.start(), rule.id, rule.severity, rule.message, prose)

    for rule_id, severity, message, pattern, flags in ((h[0], h[1], h[2], h[3], h[4]) for h in HYGIENE):
        for m in re.finditer(pattern, light, flags):
            add(m.start(), m.end() - m.start(), rule_id, severity, message, light)
    for rule_id, severity, message, pattern in PROSE_HYGIENE:
        for m in re.finditer(pattern, prose):
            add(m.start(), m.end() - m.start(), rule_id, severity, message, prose)

    for m in LIST_ENV.finditer(light):
        before = prose[: m.start()].rstrip()
        if before.endswith(":"):
            last = re.findall(r"[A-Za-z']+", before[-80:-1])
            if last and last[-1].lower() in INCOMPLETE_LAST:
                add(len(before) - 1, 1, "LIST02-INCOMPLETE-INTRO", "warning",
                    "A list must follow a complete sentence ('... are the following:'), not '... are:'", prose)
        body = m.group(2)
        if "\\begin{" in body:
            continue  # nested list: skip the punctuation check
        parts = re.split(r"\\item(?:\[[^\]]*\])?", body)
        items = [(m.start(2) + sum(len(p) + 5 for p in parts[:i]) , p) for i, p in enumerate(parts) if i > 0]
        ends = []
        for offset, raw in items:
            tail = re.sub(r"\\\\\s*$|\s+$", "", raw.rstrip())
            ends.append((offset, tail[-1:] if tail else ""))
        if len(ends) >= 2:
            chars = [c for _, c in ends]
            ok = chars[-1] == "." and all(c == ";" for c in chars[:-1]) or all(c in ".?!" for c in chars)
            if not ok:
                bad_at = next((o for o, c in ends if c == ","), ends[0][0])
                add(min(bad_at, len(light) - 1), 4, "LIST05-PUNCTUATION", "warning",
                    "List items end with ';' and the last with '.' (or every item is a full sentence ending with '.')", light)

    if "X-ACRONYM" not in disabled:
        state = acronym_state if acronym_state is not None else {"defined": set()}
        allow = set(cfg["acronym_allowlist"]) | set(cfg.get("acronym_allowlist_extra", []))
        local_defs = _acronym_defs(prose)
        for m in _ACRONYM.finditer(prose):
            token = m.group(0)
            if token in allow or re.fullmatch(r"[IVXLCDM]+", token) or re.fullmatch(r"RQ\d+|H\d+", token):
                continue
            if token in state["defined"]:
                continue
            if token in local_defs and local_defs[token] <= m.start() + 1:
                state["defined"].add(token)
                continue
            state["defined"].add(token)
            add(m.start(), len(token), "X-ACRONYM", "warning",
                f"'{token}' is used before it is defined; write the full term first: Full Term ({token})", prose)

    findings.sort(key=lambda f: (f.line, f.col, f.rule))
    seen, unique = set(), []
    for f in findings:
        key = (f.line, f.col, f.rule)
        if key not in seen:
            seen.add(key)
            unique.append(f)
    return unique


def chapter_order(path: Path) -> tuple[int, str]:
    name = path.stem.lower()
    if name == "abstract":
        return (0, name)
    m = re.fullmatch(r"chapter(\d+)", name)
    if m:
        return (int(m.group(1)), name)
    return (99, name)


def collect(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for p in paths:
        if p.is_dir():
            files += sorted(p.rglob("*.tex"), key=chapter_order)
        elif p.suffix == ".tex":
            files.append(p)
    return files


def load_config() -> dict:
    if CONFIG_FILE.exists():
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    return {}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="*", type=Path, help="files or directories (default: thesis/chapters)")
    parser.add_argument("--min-severity", choices=SEVERITY, default="warning")
    parser.add_argument("--strict", action="store_true", help="exit 1 on warnings as well as errors")
    parser.add_argument("--authors", type=int, help="number of thesis authors (default 1)")
    parser.add_argument("--max-words", type=int, help="sentence length limit (default 40)")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--list-rules", action="store_true")
    args = parser.parse_args(argv)

    if args.list_rules:
        for r in RULES:
            print(f"{r.id:28} {r.severity:8} {r.group}")
        for rid, sev, msg, *_ in HYGIENE + PROSE_HYGIENE:  # type: ignore[misc]
            print(f"{rid:28} {sev:8} LaTeX hygiene (addition)")
        print(f"{'X-ACRONYM':28} {'warning':8} Top-tier prose (addition)")
        return 0

    cfg = {**DEFAULT_CONFIG, **load_config()}
    if args.authors is not None:
        cfg["authors"] = args.authors
    if args.max_words is not None:
        cfg["max_words"] = args.max_words

    paths = args.paths or [REPO / "thesis/chapters"]
    files = collect([p if p.is_absolute() else Path.cwd() / p for p in paths])
    state: dict = {"defined": set()}
    findings: list[Finding] = []
    for f in files:
        rel = str(f.resolve().relative_to(REPO)) if f.resolve().is_relative_to(REPO) else str(f)
        findings += lint_text(f.read_text(encoding="utf-8"), rel, cfg, state)

    shown = [f for f in findings if SEVERITY[f.severity] >= SEVERITY[args.min_severity]]
    if args.format == "json":
        print(json.dumps([asdict(f) for f in shown], indent=2, ensure_ascii=False))
    else:
        for f in shown:
            print(f.text())
        counts = {s: sum(1 for f in findings if f.severity == s) for s in SEVERITY}
        hidden = len(findings) - len(shown)
        print(f"\n{len(files)} file(s): {counts['error']} error(s), {counts['warning']} warning(s), {counts['info']} info"
              + (f" ({hidden} below --min-severity hidden)" if hidden else ""), file=sys.stderr)
    failing = {"error"} | ({"warning"} if args.strict else set())
    return 1 if any(f.severity in failing for f in shown) else 0


if __name__ == "__main__":
    raise SystemExit(main())
