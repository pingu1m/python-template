"""The package rename: every spelling and path moves, migrations stay, tidy accepts the result."""

import subprocess
from pathlib import Path

import pytest

from tools import rename_package, tidy

OLD = rename_package.CURRENT_NAME
"""The package name the tool renames from."""

NEW = "room_hire"
"""A snake_case target, so the CamelCase spelling is exercised."""

CAMEL_OLD = rename_package.spellings(OLD)[1]
"""The CamelCase spelling of the current name."""


def _git(root: Path, *args: str) -> None:
    _ = subprocess.run(  # noqa: S603 -- git on a temporary repository the test builds
        ["git", *args],  # noqa: S607 -- git from PATH, as the tool itself runs it
        cwd=root,
        check=True,
        capture_output=True,
    )


def _project(root: Path) -> Path:
    """A committed repository with a package, a corpus file, a migration and a doc."""
    files = {
        f"src/{OLD}/__init__.py": f"from {OLD}.core import x\n",
        f"src/{OLD}/app.py": f'URL = "{OLD.upper()}_DATABASE_URL"\n',
        f"contracts/events/{OLD}/v1/0001.json": "{}\n",
        "contracts/events/README.md": f"`contracts/events/{OLD}/v1/`\n",
        "migrations/0001_events.sql": f"-- {OLD} stays\n",
        "docs/a.md": f"The {CAMEL_OLD}Model lives in `src/{OLD}/`.\n",
    }
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        _ = (root / name).write_text(text)
    _git(root, "init", "--quiet", "--initial-branch=main")
    _git(root, "config", "user.email", "test@example.invalid")
    _git(root, "config", "user.name", "test")
    _git(root, "add", "--all")
    _git(root, "commit", "--quiet", "--message", "generated")
    return root


def test_every_spelling_is_replaced() -> None:
    text = f"{OLD} {CAMEL_OLD} {OLD.upper()}_X"
    assert rename_package.rewrite(text, OLD, NEW) == "room_hire RoomHire ROOM_HIRE_X"


def test_rename_moves_paths_and_keeps_the_migrations(tmp_path: Path) -> None:
    root = _project(tmp_path)
    moved = rename_package.rename(root, NEW, OLD)
    assert moved == [
        f"contracts/events/{OLD}/v1/0001.json",
        "contracts/events/room_hire/v1/0001.json",
    ]
    assert (root / "src/room_hire/__init__.py").read_text() == "from room_hire.core import x\n"
    assert (root / "src/room_hire/app.py").read_text() == 'URL = "ROOM_HIRE_DATABASE_URL"\n'
    assert (root / "contracts/events/room_hire/v1/0001.json").exists()
    assert not (root / "src" / OLD).exists()
    assert (root / "docs/a.md").read_text() == "The RoomHireModel lives in `src/room_hire/`.\n"
    assert (root / "migrations/0001_events.sql").read_text() == f"-- {OLD} stays\n"
    assert tidy.check_append_only(root, "main") == []
    assert tidy.check_doc_paths(root) == []
    _git(root, "add", "--all")
    _git(root, "commit", "--quiet", "--message", "renamed")
    _git(root, "branch", "renamed")
    (root / "contracts/events/room_hire/v1/0001.json").unlink()
    assert tidy.check_append_only(root, "renamed") == []


@pytest.mark.parametrize(
    ("name", "problem"),
    [
        pytest.param("Booking", "lowercase Python identifier", id="capitals"),
        pytest.param("room-hire", "lowercase Python identifier", id="hyphen"),
        pytest.param("json", "standard-library module", id="stdlib"),
        pytest.param("class", "keyword", id="keyword"),
        pytest.param(OLD, "already called", id="same name"),
    ],
)
def test_rename_refuses_a_bad_name(name: str, problem: str) -> None:
    found = rename_package.name_problem(name)
    assert found is not None
    assert problem in found
    assert rename_package.name_problem(NEW) is None
