"""Every requirement row in `specs/` is one EARS sentence, and no spec hides open questions.

A requirement row is a table row whose first cell is `R<n>`, whatever its Evidence cell says
(a `pending:` row too). Its second cell must match one of the EARS forms (ubiquitous, WHEN, WHILE,
IF … THEN, WHERE, or WHILE followed by WHEN), hold exactly one SHALL and use none of the
ISO/IEC/IEEE 29148 "terms to avoid". Rule-based checks of this kind are the ones with measured
precision (RETA, about 92% precision and 94% recall). A spec may carry at most three
`[NEEDS CLARIFICATION` markers outside HTML comments, and none once it is approved. The files
spec-evidence skips (`README.md`, names starting with `_`) are skipped here too.
"""

import re
from pathlib import Path

from tools.spec_evidence import spec_files, spec_status

REQUIREMENT_ID = re.compile(r"R\d+")
"""A requirement row's id cell, backticks removed."""

EARS = re.compile(
    (
        r"^(?:WHILE [^,]+?,? )?(?:(?:WHEN|IF) [^,]+?,? (?:THEN )?)?(?:WHERE [^,]+?,? )?"
        r"THE [A-Z0-9 _-]+? SHALL (?:NOT )?\S.*$"
    ),
    re.IGNORECASE,
)
"""The EARS forms, with the comma before `THE <NAME> SHALL` optional (research sp-03)."""

SHALL = re.compile(r"\bshall\b", re.IGNORECASE)
"""Each SHALL in a row; a row holds exactly one behavior."""

WEAK = re.compile(
    (
        r"\b(appropriate|adequate|as needed|as appropriate|if possible|etc\.?|and/or|"
        r"user[- ]friendly|fast|quickly|easy|easily|efficient|robust|flexible|"
        r"approximately|some|several|may|might|should|could|"
        r"but not limited to|minimi[sz]e|maximi[sz]e|support)\b"
    ),
    re.IGNORECASE,
)
"""ISO/IEC/IEEE 29148 terms to avoid: each is unmeasurable or hides a second behavior."""

OPEN_QUESTION = "[NEEDS CLARIFICATION"
"""Opens an open question; the template's Open questions section gives the format."""

HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
"""An HTML comment: the template explains the marker inside one, which is not a question."""

MAX_OPEN_QUESTIONS = 3
"""The most open questions a spec may carry, after Spec Kit's limit of three."""

APPROVED = "approved"
"""The spec status under which no open question may remain."""

NOT_EARS = (
    "is not one EARS sentence; write it as `WHEN <trigger> THE SYSTEM SHALL <response>`"
    " (or the ubiquitous, WHILE, IF … THEN or WHERE form)"
)
"""The problem for a row that matches no EARS form, with the fix."""

LIST_COMMA = re.compile(r",(?! (?:THE|THEN|WHEN|IF|WHERE) )", re.IGNORECASE)
"""A comma that opens no next clause: a list inside a clause, which `EARS` reads as its end."""

LIST_IN_CLAUSE = (
    "is not one EARS sentence; a comma ends the WHEN, IF, WHILE or WHERE clause, so join a list"
    " inside one with `or` or `and`"
)
"""The problem for a row that fails `EARS` because of a `LIST_COMMA` before its SHALL."""


def check(root: Path) -> list[str]:
    """Return every problem in every spec under `root/specs`, each naming its file and row."""
    problems: list[str] = []
    for spec in spec_files(root):
        shown = str(spec.relative_to(root))
        text = spec.read_text()
        problems += [
            f"{shown}: row `{row}` {problem}"
            for row, requirement in requirement_rows(text)
            for problem in requirement_problems(requirement)
        ]
        problems += _open_question_problems(shown, text)
    return problems


def requirement_rows(text: str) -> list[tuple[str, str]]:
    """The `(id, requirement)` of every table row whose first cell is `R<n>`."""
    rows: list[tuple[str, str]] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        row = cells[0].replace("`", "")
        if REQUIREMENT_ID.fullmatch(row) and len(cells) > 1:
            rows.append((row, cells[1]))
    return rows


def requirement_problems(text: str) -> list[str]:
    """What is wrong with one requirement sentence, each phrased with its fix."""
    problems = [] if EARS.match(text) else [_not_ears_problem(text)]
    shalls = len(SHALL.findall(text))
    if shalls > 1:
        problems.append(f"has {shalls} SHALL clauses; split it into one row per SHALL")
    weak = dict.fromkeys(found.group(0) for found in WEAK.finditer(text))
    problems += [
        f'uses the weak word "{word}"; give a number or a checkable rule, or drop it'
        for word in weak
    ]
    return problems


def _not_ears_problem(text: str) -> str:
    """Why a row matches no EARS form: a list comma before its SHALL, or the form itself."""
    before_shall = SHALL.split(text, maxsplit=1)[0]
    return LIST_IN_CLAUSE if LIST_COMMA.search(before_shall) else NOT_EARS


def _open_question_problems(shown: str, text: str) -> list[str]:
    """Too many open questions, or any in an approved spec."""
    count = HTML_COMMENT.sub("", text).count(OPEN_QUESTION)
    if count > MAX_OPEN_QUESTIONS:
        return [
            (
                f"{shown}: {count} `{OPEN_QUESTION}` markers (at most {MAX_OPEN_QUESTIONS});"
                " resolve the rest into requirements, non-goals or assumptions"
            )
        ]
    if count and spec_status(text) == APPROVED:
        plural = "" if count == 1 else "s"
        return [
            (
                f"{shown}: `Status: approved` with {count} `{OPEN_QUESTION}` marker{plural};"
                " resolve each into a requirement, a non-goal or an assumption, or set"
                " `Status: draft`"
            )
        ]
    return []
