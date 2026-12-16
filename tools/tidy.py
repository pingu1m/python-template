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
- No test asserts something that is always true (`assert True`, `assert x == x`): agents write
  these to make a test pass, and they check nothing.
- Core tests use no mocks: the core is pure, so a mock there replaces the behavior under test.
  Coding agents add mocks more often than people do (Hora and Robbes, MSR 2026).
- Every repository path the docs name exists, so a rename or a deleted example can't leave the
  docs pointing at nothing: backticked paths in Markdown (see `doc_paths`), bare paths in its code
  blocks and in `PLAIN_TEXT_DOCS` (see `bare_paths`), and every backticked glob matches a file.
  A plan may name the files its own work creates or deletes in its `## Creates` and `## Deletes`
  sections (see `planned_paths`); those paths may be missing anywhere in that plan only.
- A `Tier: cheap` plan has allowed files, stop conditions and a Done when line per step
  (`tools/plan_tier.py`).
- No tracked text file holds a zero-width, bidirectional control, invisible-operator or Unicode tag
  character: invisible in review, read by agents (the Rules File Backdoor hid instructions this
  way; tag characters smuggle whole ASCII text; docs/security.md).
- Agent hooks, editor tasks and git hooks run only what the template allows
  (`tools/agent_config.py`).
- `AGENTS.md` stays under `AGENTS_MAX_LINES`: a short file of rules an agent wouldn't infer.
- The golden event corpus (the JSON files under `contracts/events/`) and the migrations are only
  ever added, never modified or deleted, compared with the merge base of `BASE_REF`; an
  `expected-state.json` there may gain keys but never change or lose one. A README there is prose
  and stays editable. A new project replaces the template's example corpus and migration once:
  the owner lists those files in `BOOTSTRAP_ALLOWANCE`, which lets them be deleted, never edited
  (docs/repository-setup.md#starting-a-new-project).
- Every file copied into `contracts/` from another repository has a lock beside it,
  `<name>.lock.json` (`source`, `commit`, `path`, `sha256`), and hashes to the lock's SHA-256, so a
  hand edit of a copy fails and every copy names the commit it came from (see `check_copy_locks`).
- In the template (where `copier.yml` exists), the project README Copier writes, `README.md.jinja`,
  starts with a title from `project_name`, every relative link in it resolves, and it never says
  "Use this template": GitHub's template button loses template updates. A project has no
  `copier.yml`, so the check skips there.
"""

import ast
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import textwrap
import tokenize
from pathlib import Path
from typing import cast

from tools import agent_config, plan_tier

MAX_LINES = 800
"""The size at which a file must be split. A prompt to look, not a law: see docs/code-quality.md."""

SOURCE_DIRS = ("src", "tests", "tools")
"""Where the Python files this check reads live."""

SUPPRESSION = re.compile(r"\bnoqa\b|pyright:\s*ignore|type:\s*ignore|pragma:\s*no\s+(mutate|cover)")
"""Comment directives that switch a check off for one line."""

FILE_LEVEL_SWITCH = re.compile(r"^#\s*(ruff:\s*noqa|pyright:(?!\s*ignore\[))")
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
    (".importlinter", "importlib", "the core must not load modules by name"),
    (".importlinter", "builtins", "the core must not call `__import__`"),
    (".importlinter", "opentelemetry", "telemetry stays in the shell"),
    (".importlinter", "psycopg", "the database stays in the shell"),
    (".importlinter", "fastapi", "HTTP stays in the shell"),
    ("pyrightconfig.json", '"typeCheckingMode": "recommended",', "every rule, failing on warnings"),
    ("pyrightconfig.json", '"reportAny": "error",', "no Any expressions"),
    ("pyrightconfig.json", '"reportExplicitAny": "error",', "no Any annotations"),
    ("pyrightconfig.json", '"reportMatchNotExhaustive": "error",', "every variant is matched"),
    ("pyrightconfig.json", '"enableTypeIgnoreComments": false', "`# type: ignore` stays inert"),
    ("ruff.toml", '"BLE",', "no blind except"),
    ("ruff.toml", '"S",', "security rules"),
    ("ruff.toml", "check-typed-exception = true", "swallowed specific errors fail too"),
]
"""Lines that must stay, because removing them would quietly switch a guarantee off."""

MOCK_MODULES = ("unittest.mock", "mock", "pytest_mock")
"""Test-double libraries that have no place in tests of the pure core."""

MOCK_FIXTURES = frozenset({"mocker", "monkeypatch"})
"""Pytest fixtures that patch behavior; a core test that asks for one is mocking."""

CORE_TESTS = "tests/core/"
"""Where the tests of the pure core live."""

STDLIB = sys.stdlib_module_names
"""Modules `tools/` may import, besides its own."""

DOC_FILES = ("AGENTS.md", "README.md", "ARCHITECTURE.md")
"""Top-level Markdown files whose paths are checked, besides everything under `DOC_DIRS`."""

DOC_DIRS = ("docs", ".claude/skills", "evals", "plans", "contracts", "specs", "verification")
"""Directories whose Markdown files' paths are checked; `docs` includes `docs/adr`."""

PLANS = "plans"
"""Where plans live; only a plan may name paths its own work creates or deletes."""

PLANNED_SECTIONS = ("## Creates", "## Deletes")
"""The sections of a plan that list the files its work creates or deletes."""

PLAIN_TEXT_DOCS = ("ops/slo.yaml",)
"""Non-Markdown files whose comments name repository paths without backticks."""

BARE_PATH = re.compile(r"[\w.-]+(?:/[\w.-]*)+")
"""A word that is a path and nothing else: no `:`, `$`, `<`, `*` or quotes."""

BARE_PATH_EDGES = "\"'()[],;:.`"
"""Punctuation a sentence or command may put around a path."""

HIDDEN_CHARACTERS = re.compile(
    r"[\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff\U000e0000-\U000e007f]"
)
"""Zero-width, bidirectional-control, word-joiner and invisible-operator, byte-order-mark and
Unicode tag characters, written as escapes here."""

AGENTS_MAX_LINES = 200
"""Claude Code's docs advise instruction files under about 200 lines; detail belongs in docs/."""

SKIPPED_DIRECTORIES = frozenset(
    {
        ".git",
        ".venv",
        "__pycache__",
        ".hypothesis",
        ".pytest_cache",
        ".ruff_cache",
        ".import_linter_cache",
        "mutants",
        "target",
    }
)
"""Tool output, skipped by the invisible-character check when the folder is not a git checkout."""

PATTERN_CHARACTERS = frozenset("*<>{}$")
"""Characters that mark a backticked token as a pattern or placeholder rather than one real path."""

GENERATED_DIRECTORIES = frozenset({"target", ".lake", ".venv", "mutants"})
"""Build-output directories that docs may name but a fresh checkout lacks."""


APPEND_ONLY_DIRS = ("contracts/events", "migrations")
"""Old events every version must read, and migrations already applied somewhere: add, never edit."""

CORPUS_DIR = "contracts/events/"
"""In the corpus only the event files are append-only; its README is prose."""

CORPUS_SUFFIX = ".json"
"""The event and expected-state files of the golden corpus."""

BOOTSTRAP_ALLOWANCE = ".github/append-only-bootstrap.txt"
"""The owner's one-time list of template example files a new project may delete, one per line."""

REUSED_PATH = "a listed path may be deleted, never written again; use a new number or folder"
"""Why a new file at a listed path fails: git sees it as an edit of the deleted file."""

DELETE_HINT = f"The owner lists an example file to delete in {BOOTSTRAP_ALLOWANCE}"
"""Points a refused deletion at the one way to delete: the owner's allowance."""

GROWING_FILE = "expected-state.json"
"""The one file name in an append-only directory that grows: a new corpus file adds its key."""

BASE_REF = "origin/main"
"""What the append-only check compares against; CI checks out full history, so it exists there."""

COPIER_SETTINGS = "copier.yml"
"""Copier's settings file: only the template has it, since Copier leaves it out of a project."""

PROJECT_README = "README.md.jinja"
"""The README Copier writes into a new project in place of this repository's `README.md`."""

COPIER_ANSWERS = ".copier-answers.yml"
"""Where a project made with Copier records its answers; the template itself has none."""

PROTOTYPE = "delivery: prototype"
"""The answers line of a project that ships as a prototype: no external CI (docs/dev-flow.md)."""

PROTOTYPE_PATHS = (".github/workflows", ".github/pull_request_template.md")
"""What `copier.yml` leaves out of a `delivery` prototype project: the CI and the pull-request
form. The gated docs it keeps may still name them, as the template's reference."""

GATED_PATHS = ("docs/prototype-flow.md",)
"""What `copier.yml` leaves out of a `delivery` gated project: the prototype flow."""

PROJECT_README_TITLE = "# {{ project_name }}"
"""The line the project README starts with, so each project's README carries its own name."""

TEMPLATE_BUTTON = "Use this template"
"""Wording that sends people to GitHub's template button instead of Copier."""

MARKDOWN_LINK = re.compile(r"\]\(([^)\s]+)\)")
"""A Markdown link; the group is its target."""

CONTRACTS_DIR = "contracts"
"""Where files copied from other repositories (another backend's scenarios) live."""

LOCK_SUFFIX = ".lock.json"
"""The ending of a copy's lock; the copy sits beside it under the file name of the lock's `path`."""

LOCK_FIELDS = ("source", "commit", "path", "sha256")
"""What a lock records: the repository, the full commit, the file there, and the copy's SHA-256."""

FULL_COMMIT = re.compile(r"[0-9a-f]{40}")
"""A full git commit id; a short one or a branch name could later name other content."""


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
    agents = root / "AGENTS.md"
    if agents.exists() and agents.read_text().count("\n") > AGENTS_MAX_LINES:
        problems.append(f"AGENTS.md: over {AGENTS_MAX_LINES} lines; move detail to docs/")
    problems += check_doc_paths(root) + plan_tier.check(root) + check_hidden_characters(root)
    problems += check_project_readme(root) + agent_config.check(root)
    return problems + check_copy_locks(root) + check_append_only(root)


def check_copy_locks(root: Path) -> list[str]:
    """Return a problem for each lock under `contracts/` that is malformed or its copy's hash."""
    contracts = root / CONTRACTS_DIR
    locks = sorted(contracts.rglob(f"*{LOCK_SUFFIX}")) if contracts.is_dir() else []
    return [problem for lock in locks for problem in lock_problems(root, lock)]


def lock_problems(root: Path, lock_path: Path) -> list[str]:
    """Why one lock fails: a missing field, a short commit, or a copy that doesn't hash to it."""
    shown = str(lock_path.relative_to(root))
    lock = _json_object(lock_path.read_text())
    values = [lock.get(field) for field in LOCK_FIELDS]
    if not all(isinstance(value, str) for value in values):
        return [f"{shown}: needs JSON with string fields {', '.join(LOCK_FIELDS)}"]
    source, commit, upstream, sha256 = (str(value) for value in values)
    problems: list[str] = []
    if not FULL_COMMIT.fullmatch(commit):
        problems.append(f"{shown}: `commit` must be a full 40-character commit id")
    copy = lock_path.parent / Path(upstream).name
    copy_shown = str(copy.relative_to(root))
    if not copy.is_file():
        return [*problems, f"{copy_shown}: missing; copy `{upstream}` from {source}@{commit}"]
    actual = hashlib.sha256(copy.read_bytes()).hexdigest()
    if actual != sha256:
        again = f"copy the file from {source}@{commit} and update the lock, never edit the copy"
        problems.append(f"{copy_shown}: SHA-256 {actual} differs from the lock's {sha256}; {again}")
    return problems


def check_project_readme(root: Path) -> list[str]:
    """Return the project README's problems: its title, the template button, missing links."""
    if not (root / COPIER_SETTINGS).exists():
        return []
    path = root / PROJECT_README
    text = path.read_text() if path.exists() else ""
    problems: list[str] = []
    if not text.startswith(PROJECT_README_TITLE):
        problems.append(f"{PROJECT_README}: must start with `{PROJECT_README_TITLE}`")
    if TEMPLATE_BUTTON in text:
        problems.append(
            f'{PROJECT_README}: says "{TEMPLATE_BUTTON}"; projects are made with Copier'
        )
    problems += [
        f"{PROJECT_README}: links to `{link}`, which does not exist"
        for link in relative_links(text)
        if not (root / link).exists()
    ]
    return problems


def relative_links(text: str) -> list[str]:
    """The target of every Markdown link that is a repository path, without its `#anchor`."""
    targets = (found.group(1).split("#")[0] for found in MARKDOWN_LINK.finditer(text))
    return [target for target in targets if target and ":" not in target and target[0] != "/"]


def check_append_only(root: Path, base_ref: str = BASE_REF) -> list[str]:
    """Return a problem for each file under `APPEND_ONLY_DIRS` changed or deleted since the base.

    A folder that is not a git checkout has no history to compare and is skipped. A checkout
    without the base is skipped outside CI and fails in CI, where full history is fetched.
    """
    if not (root / ".git").exists():
        return []
    base = _git_output(root, "merge-base", base_ref, "HEAD")
    if base is None:
        return [f"append-only: no merge base with `{base_ref}`"] if os.environ.get("CI") else []
    changed = _git_output(
        root,
        "diff",
        "--name-status",
        "--no-renames",
        "--diff-filter=MD",
        base,
        "--",
        *APPEND_ONLY_DIRS,
    )
    allowed = bootstrap_allowance(root)
    problems: list[str] = []
    for line in (changed or "").splitlines():
        status, _, path = line.partition("\t")
        if not is_append_only(path):
            continue
        if status == "M" and Path(path).name == GROWING_FILE:
            problems += _growing_file_problems(root, base, path)
        elif status == "M" and path in allowed:
            problems.append(f"{path}: append-only; {REUSED_PATH}")
        elif status == "D" and path not in allowed:
            problems.append(
                f"{path}: append-only; add a new file instead of deleting this one. {DELETE_HINT}"
            )
        elif status == "M":
            problems.append(f"{path}: append-only; add a new file instead of changing this one")
    return problems


def is_append_only(path: str) -> bool:
    """Whether a file under `APPEND_ONLY_DIRS` is data that must never change: not a README."""
    return not path.startswith(CORPUS_DIR) or path.endswith(CORPUS_SUFFIX)


def bootstrap_allowance(root: Path) -> list[str]:
    """The files the owner allows a new project to delete once, one exact path per line."""
    path = root / BOOTSTRAP_ALLOWANCE
    lines = path.read_text().splitlines() if path.exists() else []
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def _growing_file_problems(root: Path, base: str, path: str) -> list[str]:
    """An `expected-state.json` may gain keys; every key it had must keep its exact value."""
    before = _json_object(_git_output(root, "show", f"{base}:{path}") or "{}")
    after = _json_object((root / path).read_text())
    return [
        f"{path}: `{key}` changed or was removed; this file only gains keys"
        for key, value in before.items()
        if after.get(key) != value
    ]


def _json_object(text: str) -> dict[str, object]:
    """A JSON object; anything else reads as empty, so a broken file fails the corpus test."""
    try:
        loaded = cast("object", json.loads(text))
    except json.JSONDecodeError:
        return {}
    return cast("dict[str, object]", loaded) if isinstance(loaded, dict) else {}


def _git_output(root: Path, *args: str) -> str | None:
    """Git's trimmed stdout, or None when git is missing or the command fails."""
    try:
        done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def check_hidden_characters(root: Path) -> list[str]:
    """Return a problem for each invisible control character in a tracked or new text file."""
    problems: list[str] = []
    for shown in _repository_files(root):
        text = _read_text(root / shown)
        if text is not None:
            problems += hidden_characters(shown, text)
    return problems


def _read_text(path: Path) -> str | None:
    """The file as UTF-8 text, or None for binary or unreadable files, which the check skips."""
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError, OSError:
        return None


def hidden_characters(shown: str, text: str) -> list[str]:
    """Return one problem per invisible character (`HIDDEN_CHARACTERS`) in `text`."""
    return [
        f"{shown}:{number}: invisible character U+{ord(found.group()):04X}; delete it"
        for number, line in enumerate(text.split("\n"), start=1)
        for found in HIDDEN_CHARACTERS.finditer(line)
    ]


def _repository_files(root: Path) -> list[str]:
    """Git's tracked and untracked, not-ignored files; every file when `root` is no repository."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if listed.returncode == 0:
        return [name for name in listed.stdout.split("\0") if name]
    return sorted(
        str(path.relative_to(root))
        for path in root.rglob("*")
        if path.is_file() and not SKIPPED_DIRECTORIES.intersection(path.parts)
    )


def check_doc_paths(root: Path) -> list[str]:
    """Return a problem for each path or glob in the docs that names no file."""
    docs = [root / name for name in DOC_FILES if (root / name).exists()]
    for directory in DOC_DIRS:
        docs += sorted((root / directory).rglob("*.md")) if (root / directory).is_dir() else []
    plain = [root / name for name in PLAIN_TEXT_DOCS if (root / name).exists()]
    problems: list[str] = []
    for doc in [*docs, *plain]:
        shown = str(doc.relative_to(root))
        text = doc.read_text()
        paths = (
            bare_paths(text)
            if doc in plain
            else [*doc_paths(text), *bare_paths(text, code_blocks_only=True)]
        )
        planned: set[str] = set(planned_paths(text)) if doc.parent == root / PLANS else set()
        problems += [
            f"{shown}: `{path}` does not exist; fix or drop the reference"
            for path in dict.fromkeys(paths)
            if path not in planned and _names_missing_path(root, path)
        ]
        problems += [
            f"{shown}: `{glob}` matches no file; fix or drop the reference"
            for glob in doc_globs(text)
            if _names_repository(root, glob) and not any(root.glob(glob.removeprefix("./")))
        ]
    return problems


def _names_repository(root: Path, path: str) -> bool:
    """Whether `path` starts in a folder of this repository that a fresh checkout has."""
    parts = path.removeprefix("./").rstrip("/").split("/")
    top = parts[0]
    return (
        top not in {"", ".", ".."}
        and (root / top).is_dir()
        and not GENERATED_DIRECTORIES & set(parts)
    )


def _names_missing_path(root: Path, path: str) -> bool:
    """Whether `path` names a file or folder in this repository that does not exist.

    A path the project's `delivery` answer left in the template is not missing: the docs name it
    as the template's reference.
    """
    shown = path.removeprefix("./")
    left_in_the_template = paths_left_in_the_template(root)
    if any(shown == left or shown.startswith(f"{left}/") for left in left_in_the_template):
        return False
    return _names_repository(root, path) and not (root / shown).exists()


def is_prototype(root: Path) -> bool:
    """Whether Copier made this project with `delivery` prototype: no external CI."""
    answers = root / COPIER_ANSWERS
    lines = answers.read_text().splitlines() if answers.exists() else []
    return PROTOTYPE in (line.strip() for line in lines)


def paths_left_in_the_template(root: Path) -> tuple[str, ...]:
    """The paths the project's `delivery` answer left out; none in the template itself."""
    if (root / COPIER_SETTINGS).exists() or not (root / COPIER_ANSWERS).exists():
        return ()
    return PROTOTYPE_PATHS if is_prototype(root) else GATED_PATHS


def planned_paths(plan: str) -> list[str]:
    """Return the backticked paths in a plan's `PLANNED_SECTIONS`."""
    in_planned_section = False
    lines: list[str] = []
    for line in plan.splitlines():
        if line.startswith("## "):
            in_planned_section = line.strip() in PLANNED_SECTIONS
        if in_planned_section:
            lines.append(line)
    return doc_paths("\n".join(lines))


def bare_paths(text: str, *, code_blocks_only: bool = False) -> list[str]:
    """Return the words that are paths: in fenced code blocks only, or anywhere in the text."""
    in_code_block = False
    paths: list[str] = []
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block or not code_blocks_only:
            words = (word.strip(BARE_PATH_EDGES) for word in line.split())
            paths += [word for word in words if BARE_PATH.fullmatch(word)]
    return paths


def doc_globs(text: str) -> list[str]:
    """Return backticked tokens outside code blocks that are a glob over one path, like `a/*.py`."""
    in_code_block = False
    globs: list[str] = []
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_code_block = not in_code_block
            continue
        if not in_code_block:
            globs += [
                token
                for token in line.split("`")[1::2]
                if "/" in token
                and "*" in token
                and not any(character.isspace() for character in token)
                and not (PATTERN_CHARACTERS - {"*"}) & set(token)
            ]
    return globs


def doc_paths(text: str) -> list[str]:
    """Return backticked tokens outside code blocks that look like one path: a `/`, no spaces."""
    in_code_block = False
    paths: list[str] = []
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            continue
        paths += [
            token
            for token in line.split("`")[1::2]
            if "/" in token
            and not any(character.isspace() for character in token)
            and not PATTERN_CHARACTERS & set(token)
        ]
    return paths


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
    if shown.startswith("tests/"):
        tree = ast.parse(text)
        problems += [
            f"{shown}:{number}: assertion is always true; assert what the code must do"
            for number in _tautologies(tree)
        ]
        if shown.startswith(CORE_TESTS):
            problems += [
                f"{shown}:{number}: mock in a core test; the core is pure, call it directly"
                for number in _mocks(tree)
            ]
    return problems


def _tautologies(tree: ast.Module) -> list[int]:
    """Return the line of each `assert` that cannot fail, whatever the code under test does."""
    found: list[int] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assert):
            continue
        test = node.test
        truthy = isinstance(test, ast.Constant) and bool(test.value)
        non_empty = isinstance(test, ast.Tuple | ast.List) and bool(test.elts)
        if truthy or non_empty or _same_both_sides(test):
            found.append(node.lineno)
    return found


def _same_both_sides(test: ast.expr) -> bool:
    """Whether a comparison like `x == x` or `x is x` compares one expression with itself."""
    reflexive = (ast.Eq, ast.Is, ast.LtE, ast.GtE)
    return (
        isinstance(test, ast.Compare)
        and len(test.ops) == 1
        and isinstance(test.ops[0], reflexive)
        and ast.dump(test.left) == ast.dump(test.comparators[0])
    )


def _mocks(tree: ast.Module) -> list[int]:
    """Return the line of each mock import or mock fixture parameter."""
    found: list[int] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import | ast.ImportFrom) and _imports_a_mock(node):
            found.append(node.lineno)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            parameters = {argument.arg for argument in node.args.args}
            if parameters & MOCK_FIXTURES:
                found.append(node.lineno)
    return found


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


def _imports_a_mock(node: ast.Import | ast.ImportFrom) -> bool:
    """Whether an import statement brings in a test-double library."""
    if isinstance(node, ast.Import):
        names = [alias.name for alias in node.names]
    else:
        module = node.module or ""
        names = [module, *(f"{module}.{alias.name}" for alias in node.names)]
    return any(name in MOCK_MODULES for name in names)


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
