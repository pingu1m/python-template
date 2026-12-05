"""Rename the package, and every name made from it, in one pass.

    uv run python -m tools.rename_package NEW_NAME

Run it once in a new project, on a clean working tree, before replacing the example domain. It
replaces `CURRENT_NAME` in its three spellings (`ledger`, `Ledger`, `LEDGER`; for a snake_case
name the middle one is CamelCase) in every tracked text file, and moves every tracked path
that contains it: the package, the spec, the scenarios, the API contract, the event corpus,
the Lean model when the project has one, environment variables, telemetry names and docs
alike, and this file too, so it can run again. The migrations are append-only and name no
package, so they are left alone. Moving the event corpus deletes its old paths, which tidy
refuses unless the owner allows it, so the old and the new paths of each example corpus file
are written to tidy's `BOOTSTRAP_ALLOWANCE` for the owner to review: the old ones go in this
PR, the new ones when the example domain is replaced.

Prose calls the example by its domain (bank accounts), never by the package name, so after a
rename the docs don't read as if the example were the new product (a template test keeps it so).

Afterwards run `uv lock` (owner-approved), `uv run ruff format .` and the gate, and commit the
result as one PR (docs/repository-setup.md#starting-a-new-project).
"""

import keyword
import re
import subprocess
import sys
from pathlib import Path

from tools import tidy

CURRENT_NAME = "ledger"
"""The package's name today; this tool rewrites it here as well, so a second run starts from it."""

VALID_NAME = re.compile(r"^[a-z][a-z0-9_]*$")
"""A lowercase Python identifier: the package, the console script and the env-var prefix."""

ROOT = Path(__file__).resolve().parent.parent
"""The repository root."""


def spellings(name: str) -> list[str]:
    """The three spellings of `name` the repository uses: upper, CamelCase and lower."""
    return [name.upper(), "".join(part.capitalize() for part in name.split("_")), name]


def rewrite(text: str, old: str, new: str) -> str:
    """`text` with every spelling of `old` replaced by the same spelling of `new`."""
    for before, after in zip(spellings(old), spellings(new), strict=True):
        text = text.replace(before, after)
    return text


def name_problem(new: str, old: str = CURRENT_NAME) -> str | None:
    """Why `new` can't be the package name, or None when it can."""
    if not VALID_NAME.match(new):
        return f"`{new}` is not a lowercase Python identifier"
    if keyword.iskeyword(new) or new in sys.stdlib_module_names:
        return f"`{new}` is a Python keyword or standard-library module"
    if new == old:
        return f"the package is already called `{old}`"
    return None


def rename(root: Path, new: str, old: str = CURRENT_NAME) -> list[str]:
    """Rename `old` to `new` across the repository; return each moved corpus file's two paths."""
    tracked = _git(root, "ls-files", "-z").split("\0")
    moved_corpus: list[str] = []
    for shown in filter(None, tracked):
        if shown.startswith("migrations/"):
            continue
        path = root / shown
        text = _read_text(path)
        if text is not None and rewrite(text, old, new) != text:
            _ = path.write_text(rewrite(text, old, new))
        target = rewrite(shown, old, new)
        if target != shown:
            (root / target).parent.mkdir(parents=True, exist_ok=True)
            _ = _git(root, "mv", shown, target)
            if shown.startswith(tidy.APPEND_ONLY_DIRS) and tidy.is_append_only(shown):
                moved_corpus += [shown, target]
    _remove_empty_folders(root)
    _allow_deletion(root, moved_corpus)
    return moved_corpus


def _remove_empty_folders(root: Path) -> None:
    """Delete the folders the moves emptied, deepest first; git keeps no empty folders anyway."""
    folders = [path for path in root.glob("**/*") if path.is_dir() and ".git" not in path.parts]
    for folder in sorted(folders, key=lambda path: len(path.parts), reverse=True):
        if not any(folder.iterdir()):
            folder.rmdir()


def _allow_deletion(root: Path, paths: list[str]) -> None:
    if not paths:
        return
    allowance = root / tidy.BOOTSTRAP_ALLOWANCE
    allowance.parent.mkdir(parents=True, exist_ok=True)
    header = "# Example files a new project may delete once; owner-approved (tools/tidy.py).\n"
    kept = allowance.read_text() if allowance.exists() else header
    _ = allowance.write_text(kept + "".join(f"{path}\n" for path in paths))


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError, OSError:
        return None


def _git(root: Path, *args: str, check: bool = True) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=check
    ).stdout


def main(argv: list[str]) -> int:
    """Check the name and the working tree, rename, and say what is left to do."""
    if len(argv) != 1:
        _ = sys.stderr.write("usage: uv run python -m tools.rename_package NEW_NAME\n")
        return 2
    problem = name_problem(argv[0])
    if problem is None and _git(ROOT, "status", "--porcelain").strip():
        problem = "the working tree has changes; commit or stash them first"
    if problem is not None:
        _ = sys.stderr.write(f"rename_package: {problem}\n")
        return 1
    moved = rename(ROOT, argv[0])
    left = _git(ROOT, "grep", "-il", CURRENT_NAME, check=False).split()
    report = [
        f"renamed `{CURRENT_NAME}` to `{argv[0]}`",
        f"{len(moved)} example corpus paths listed in {tidy.BOOTSTRAP_ALLOWANCE} for the owner",
        f"files still naming `{CURRENT_NAME}`, to review by hand: {', '.join(left) or 'none'}",
        "next: `uv lock`, `uv run ruff format .`, `uv run python -m tools.gate ci`",
    ]
    _ = sys.stdout.write("\n".join(report) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
