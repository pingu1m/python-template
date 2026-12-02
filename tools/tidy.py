"""Structural rules that Ruff and basedpyright don't cover.

- A Python file has at most `MAX_LINES` lines.
- Every suppression (`noqa`, `pyright: ignore`, `pragma: no mutate`, ...) gives a reason after
  ` -- `, and no file switches a checker off with a file-level `# ruff: noqa` or `# pyright:` mode.
- Every to-do marker names an issue, like `TODO(#123)`.
- Comments describe the end state, not the change history (see `HISTORY_OPENINGS`).
- No commented-out code: agents copy it back into new code (Comment Traps, FSE 2026).
- Every module-level constant has a docstring saying what it is and why it has that value.
- The guard config that keeps the core pure and the type checker strict is still present.
- `tools/` imports only the standard library, so the gate can't depend on what it checks.
"""

import ast
import io
import re
import sys
import textwrap
import tokenize
from pathlib import Path

MAX_LINES = 800
"""The size at which a file must be split. A prompt to look, not a law: see docs/code-quality.md."""

SOURCE_DIRS = ("src", "tests", "tools")
"""Where the Python files this check reads live."""

SUPPRESSION = re.compile(r"\bnoqa\b|pyright:\s*ignore|type:\s*ignore|pragma:\s*no\s+(mutate|cover)")
"""Comment directives that switch a check off for one line."""

FILE_LEVEL_SWITCH = re.compile(r"^#\s*(ruff:\s*noqa|pyright:\s*(?!ignore\[))")
"""Comment directives that weaken a checker for a whole file."""

TASK_MARKER = re.compile(r"\b(TO" + r"DO|FIX" + r"ME)\b(?!\(#\d+\))")
"""A to-do marker without an issue number. Split so this file does not flag itself."""

HISTORY_OPENINGS = (
    "added",
    "changed",
    "now ",
    "previously",
    "was ",
    "fixed",
    "updated",
    "removed",
    "replaced",
)
"""Openings that mark a comment as change history rather than an explanation of the code."""

REQUIRED_LINES = [
    (".importlinter", "[importlinter:contract:core-is-pure]", "the core-purity contract"),
    (".importlinter", "include_external_packages = True", "the core must not import I/O packages"),
    (".importlinter", "ledger.core", "the core is the contract's source"),
    (".importlinter", "random", "the core must not draw random numbers"),
    (".importlinter", "time", "the core must not read the clock"),
    (".importlinter", "os", "the core must not touch the environment or files"),
    (".importlinter", "pydantic", "boundary parsing stays at the edge"),
    ("pyrightconfig.json", '"typeCheckingMode": "recommended",', "every rule, failing on warnings"),
    ("pyrightconfig.json", '"reportAny": "error",', "no Any expressions"),
    ("pyrightconfig.json", '"reportExplicitAny": "error",', "no Any annotations"),
    ("ruff.toml", '"BLE",', "no blind except"),
    ("ruff.toml", '"S",', "security rules"),
]
"""Lines that must stay, because removing them would quietly switch a guarantee off."""

STDLIB = sys.stdlib_module_names
"""Modules `tools/` may import, besides its own."""


def check(root: Path) -> list[str]:
    """Return every violation found, one line each."""
    problems: list[str] = []
    for directory in SOURCE_DIRS:
        for path in sorted((root / directory).rglob("*.py")):
            shown = str(path.relative_to(root))
            text = path.read_text()
            problems += check_text(shown, text)
            if directory == "tools":
                problems += _check_std_only(shown, text, root / "tools")
    for path, line, why in REQUIRED_LINES:
        lines = (root / path).read_text().splitlines() if (root / path).exists() else []
        if line not in (candidate.split("  #")[0].strip() for candidate in lines):
            problems.append(f"{path}: missing `{line}` ({why})")
    return problems


def check_text(shown: str, text: str) -> list[str]:
    """Return the violations in one file's text."""
    problems: list[str] = []
    if text.count("\n") > MAX_LINES:
        problems.append(f"{shown}: over {MAX_LINES} lines; split it")
    comments = _comments(text)
    for number, comment in comments:
        problems += [f"{shown}:{number}: {problem}" for problem in _comment_problems(comment)]
    problems += [
        f"{shown}:{number}: commented-out code; delete it" for number in _code_blocks(comments)
    ]
    problems += [
        f"{shown}:{number}: constant without a docstring below it"
        for number in _bare_constants(text)
    ]
    return problems


def _comment_problems(comment: str) -> list[str]:
    body = comment.lstrip("#").strip()
    problems: list[str] = []
    if SUPPRESSION.search(comment) and not re.search(r" -- \S", comment):
        problems.append("suppression without a reason; write `# noqa: CODE -- why`")
    if FILE_LEVEL_SWITCH.match(comment):
        problems.append("file-level checker switch; suppress single lines, with a reason")
    if TASK_MARKER.search(comment):
        problems.append("to-do marker without an issue; write TODO(#123)")
    if body.lower().startswith(HISTORY_OPENINGS):
        problems.append(
            "comment describes change history; say why the code is so, history goes in the commit"
        )
    return problems


def _comments(text: str) -> list[tuple[int, str]]:
    """Return `(line, text)` for every `#` comment; docstrings and strings are not comments."""
    tokens = tokenize.generate_tokens(io.StringIO(text).readline)
    return [(token.start[0], token.string) for token in tokens if token.type == tokenize.COMMENT]


def _code_blocks(comments: list[tuple[int, str]]) -> list[int]:
    """Return the first line of each run of consecutive comments that parses as Python code."""
    found: list[int] = []
    block: list[tuple[int, str]] = []
    for number, comment in [*comments, (-1, "")]:
        if block and number == block[-1][0] + 1:
            block.append((number, comment))
            continue
        if block and _is_code(textwrap.dedent("\n".join(c[1:] for _, c in block)).strip()):
            found.append(block[0][0])
        block = [(number, comment)]
    return found


def _is_code(text: str) -> bool:
    """Whether comment text is a Python statement rather than prose or a single word."""
    if not text or SUPPRESSION.search(text):
        return False
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return False
    plain = (ast.Name, ast.Constant, ast.Attribute)
    return not all(
        isinstance(node, ast.Expr) and isinstance(node.value, plain) for node in tree.body
    )


def _bare_constants(text: str) -> list[int]:
    """Return the line of each module-level UPPER_CASE assignment not followed by a docstring."""
    body = ast.parse(text).body
    found: list[int] = []
    for index, node in enumerate(body):
        target = node.target if isinstance(node, ast.AnnAssign) else None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
        if not (isinstance(target, ast.Name) and target.id.isupper()):
            continue
        after = body[index + 1] if index + 1 < len(body) else None
        if not (isinstance(after, ast.Expr) and _is_string(after.value)):
            found.append(node.lineno)
    return found


def _is_string(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and isinstance(node.value, str)


def _check_std_only(shown: str, text: str, tools: Path) -> list[str]:
    own = {"tools", *(path.stem for path in tools.glob("*.py"))}
    problems: list[str] = []
    for node in ast.walk(ast.parse(text)):
        names = [a.name for a in node.names] if isinstance(node, ast.Import) else []
        if isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names = [node.module]
        for name in names:
            top = name.split(".")[0]
            if top not in STDLIB and top not in own:
                problems.append(f"{shown}: imports `{top}`; tools/ uses the standard library only")
    return problems
