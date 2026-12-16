"""The agent hooks in `.claude/hooks/`: the tree they check, the skip guard and the Stop loop guard.

A fake `uv` stands in for the gate: it records the folder it ran in and exits with the status the
test sets, so these tests run in milliseconds and check the scripts, not the gate.
"""

import json
import os
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import pytest

from tools import gate

ROOT = Path(__file__).resolve().parents[2]
"""The repository root."""

HOOKS = ROOT / ".claude" / "hooks"
"""The hook scripts under test."""

FAKE_UV = '#!/bin/sh\npwd >> "$UV_LOG"\nexit "$(cat "$UV_STATUS")"\n'
"""Records where it ran and exits with the status in `$UV_STATUS`."""

GIVE_UP = "Gate still red after 3 tries. Write the handoff in the plan and stop."
"""What the Stop hook says when it lets the agent stop on a red gate."""


@dataclass(frozen=True, slots=True)
class Sandbox:
    """A main checkout, a second worktree of it, and the fake `uv`'s log and status files."""

    main: Path
    worktree: Path
    environment: dict[str, str]
    log: Path
    status: Path

    def run(self, hook: str, payload: Mapping[str, object]) -> subprocess.CompletedProcess[str]:
        """Run one hook script with `payload` as its JSON input."""
        return subprocess.run(  # noqa: S603 -- runs this repository's own hook script
            ["bash", str(HOOKS / hook)],  # noqa: S607 -- bash from PATH, as Claude Code runs hooks
            input=json.dumps(payload),
            env=self.environment,
            capture_output=True,
            text=True,
            check=False,
        )

    def folders(self) -> list[Path]:
        """Where the fake `uv` ran, in order."""
        lines = self.log.read_text().splitlines() if self.log.exists() else []
        return [Path(line).resolve() for line in lines]


@pytest.fixture
def sandbox(tmp_path: Path) -> Sandbox:
    main = tmp_path / "main"
    worktree = tmp_path / "worktree"
    main.mkdir()
    _git(main, "init", "--quiet")
    _ = (main / "a.txt").write_text("a\n")
    _git(main, "add", "a.txt")
    _git(main, "commit", "--quiet", "-m", "first")
    _git(main, "worktree", "add", "--quiet", str(worktree))
    _ = (worktree / "new.txt").write_text("unfinished\n")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    uv = bin_dir / "uv"
    _ = uv.write_text(FAKE_UV)
    uv.chmod(0o755)
    status = tmp_path / "status"
    _ = status.write_text("0")
    log = tmp_path / "uv.log"
    state = tmp_path / "state"
    state.mkdir()
    environment = {
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(tmp_path),
        "CLAUDE_PROJECT_DIR": str(main),
        "TMPDIR": str(state),
        "UV_LOG": str(log),
        "UV_STATUS": str(status),
    }
    return Sandbox(main.resolve(), worktree.resolve(), environment, log, status)


def _git(folder: Path, *args: str) -> None:
    identity = ["-c", "user.name=test", "-c", "user.email=test@example.com"]
    _ = subprocess.run(  # noqa: S603 -- git on a temporary repository the test builds
        ["git", "-C", str(folder), *identity, *args],  # noqa: S607 -- git from PATH, as the hooks run it
        check=True,
    )


@pytest.mark.parametrize("hook", ["before-stop.sh", "after-edit.sh"])
def test_a_hook_checks_the_worktree_the_agent_is_in(sandbox: Sandbox, hook: str) -> None:
    done = sandbox.run(hook, {"session_id": "s1", "cwd": str(sandbox.worktree / "")})
    assert done.returncode == 0, done.stderr
    assert sandbox.folders()
    assert set(sandbox.folders()) == {sandbox.worktree}


def test_without_a_cwd_a_hook_falls_back_to_the_project_folder(sandbox: Sandbox) -> None:
    _ = (sandbox.main / "new.txt").write_text("unfinished\n")
    done = sandbox.run("before-stop.sh", {"session_id": "s1"})
    assert done.returncode == 0, done.stderr
    assert sandbox.folders() == [sandbox.main]


def test_the_stop_hook_skips_the_gate_on_a_clean_tree(sandbox: Sandbox) -> None:
    done = sandbox.run("before-stop.sh", {"session_id": "s1", "cwd": str(sandbox.main)})
    assert (done.returncode, sandbox.folders()) == (0, [])


def test_the_stop_hook_lets_the_agent_stop_after_three_blocks(sandbox: Sandbox) -> None:
    _ = sandbox.status.write_text("1")
    payload = {"session_id": "s1", "cwd": str(sandbox.worktree)}
    codes = [sandbox.run("before-stop.sh", payload).returncode for _ in range(3)]
    assert codes == [2, 2, 2]
    fourth = sandbox.run("before-stop.sh", payload)
    assert (fourth.returncode, fourth.stderr.strip()) == (0, GIVE_UP)
    other_session = sandbox.run("before-stop.sh", {**payload, "session_id": "s2"})
    assert other_session.returncode == 2


def test_a_green_gate_resets_the_stop_hook_count(sandbox: Sandbox) -> None:
    payload = {"session_id": "s1", "cwd": str(sandbox.worktree)}
    codes: list[int] = []
    for status in ("1", "1", "0", "1", "1", "1"):
        _ = sandbox.status.write_text(status)
        codes.append(sandbox.run("before-stop.sh", payload).returncode)
    assert codes == [2, 2, 0, 2, 2, 2]


@pytest.mark.parametrize(
    ("command", "blocked"),
    [
        pytest.param('git commit --no-verify -m "x"', True, id="no-verify first"),
        pytest.param('git commit -m "x" --no-verify', True, id="no-verify last"),
        pytest.param("git push --no-verify origin main", True, id="push no-verify"),
        pytest.param('git commit -nm "x"', True, id="combined -nm"),
        pytest.param('git commit -n -m "x"', True, id="-n"),
        pytest.param('HUSKY=0 git commit -m "x"', True, id="HUSKY"),
        pytest.param('SKIP=secrets git commit -m "x"', True, id="SKIP"),
        pytest.param('git -c core.hooksPath=/dev/null commit -m "x"', True, id="hooksPath"),
        pytest.param("rm .git/hooks/pre-commit", True, id="delete a hook"),
        pytest.param('git commit -am "fix: x"', False, id="commit -am"),
        pytest.param("uv run pytest -n auto", False, id="pytest -n"),
        pytest.param("cargo nextest run", False, id="nextest"),
        pytest.param("NEXT_SKIP=1 pnpm build", False, id="other SKIP variable"),
    ],
)
def test_the_bash_guard_blocks_skipping_git_hooks(
    sandbox: Sandbox, command: str, *, blocked: bool
) -> None:
    payload = {
        "session_id": "s1",
        "cwd": str(sandbox.main),
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
    }
    done = sandbox.run("before-bash.sh", {**payload, "tool_input": {"command": command}})
    assert done.returncode == (2 if blocked else 0), done.stderr
    assert ("never skip it" in done.stderr) is blocked


def test_the_stop_hook_and_the_pre_push_hook_run_the_one_fast_gate() -> None:
    fast = "uv run --locked --quiet python -m tools.gate fast"
    assert fast in (HOOKS / "before-stop.sh").read_text()
    assert f"entry: {fast}\n" in (ROOT / ".pre-commit-config.yaml").read_text()
    assert set(gate.FAST) < {name for name, _ in gate.GATES}


def test_the_settings_register_the_bash_guard_and_deny_the_easy_skips() -> None:
    settings = cast(
        "dict[str, dict[str, list[dict[str, object]]]]",
        json.loads((ROOT / ".claude" / "settings.json").read_text()),
    )
    guard = '"$CLAUDE_PROJECT_DIR"/.claude/hooks/before-bash.sh'
    [entry] = settings["hooks"]["PreToolUse"]
    assert entry == {"matcher": "Bash", "hooks": [{"type": "command", "command": guard}]}
    deny = cast("list[str]", settings["permissions"]["deny"])
    assert {"Bash(git commit -n:*)", "Bash(git push --no-verify:*)"} <= set(deny)


def test_stop_requires_persistence_notes_for_a_staged_migration(sandbox: Sandbox) -> None:
    root = sandbox.main
    (root / "migrations").mkdir()
    _ = (root / "migrations" / "202612161200_notes.sql").write_text(
        "CREATE TABLE notes (id INT);\n"
    )
    _git(root, "add", "migrations/202612161200_notes.sql")
    payload = {"session_id": "docs", "cwd": str(root)}
    result = sandbox.run("before-stop.sh", payload)
    assert result.returncode == 2
    assert "docs/persistence.md" in result.stderr
    assert "update-docs" in result.stderr
    (root / "docs").mkdir()
    _ = (root / "docs" / "persistence.md").write_text("The notes table stores IDs.\n")
    assert sandbox.run("before-stop.sh", payload).returncode == 0
