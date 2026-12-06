"""Agent config and git hook config run only what the template allows (docs/security.md).

Attacks plant commands in these files: the Mini Shai-Hulud worm added a `.claude/settings.json`
hook and a `.vscode/tasks.json` task that runs on folder open. So tidy checks that:

- `.claude/settings.json` declares only the hook events in `HOOK_EVENTS`, and every hook command
  is one script under `"$CLAUDE_PROJECT_DIR"/.claude/hooks/`.
- `.vscode/tasks.json` has no task that runs on folder open.
- Every `entry:` in `.pre-commit-config.yaml` is the gate, gitleaks, `uv lock --check`, or a tool
  the gate already runs, so a git hook never checks something CI does not; every `rev:` is a full
  commit id, since a tag can be moved.
"""

import json
import re
from pathlib import Path
from typing import cast

SETTINGS = ".claude/settings.json"
"""The agent settings file the template ships."""

HOOK_EVENTS = ("PreToolUse", "PostToolUse", "Stop")
"""The hook events the template uses; a new one is an owner decision, made here."""

HOOK_COMMAND = re.compile(r'"\$CLAUDE_PROJECT_DIR"/\.claude/hooks/[\w-]+\.sh')
"""A hook command: one script in the project's hooks folder, with nothing chained after it."""

TASKS = ".vscode/tasks.json"
"""VS Code's task file; a task there can run when the folder opens."""

FOLDER_OPEN = re.compile(r'"runOn"\s*:\s*"folderOpen"')
"""A task setting that runs the task, unasked, whenever the folder opens."""

HOOK_CONFIG = ".pre-commit-config.yaml"
"""The git hook config prek reads."""

HOOK_ENTRIES = (
    "uv run --locked --quiet python -m tools.gate",
    "uv run --locked --quiet ruff",
    "uv run --locked --quiet typos",
    "uv lock --check",
    "gitleaks git",
)
"""The commands a git hook may run: the gate, tools it runs, the lockfile check and gitleaks."""

SHELL_CHARACTERS = frozenset(";&|$`<>")
"""Characters that would chain or redirect another command after an allowed one."""

ENTRY = re.compile(r"^\s*entry:\s*(.+?)\s*$")
"""A hook's `entry:` line; the group is the command."""

REV = re.compile(r"""^\s*rev:\s*['"]?([^'"\s#]+)""")
"""A remote hook repository's `rev:` line; the group is the revision."""

FULL_COMMIT = re.compile(r"[0-9a-f]{40}")
"""A full git commit id."""


def check(root: Path) -> list[str]:
    """Return every agent-config and hook-config problem under `root`."""
    problems: list[str] = []
    if (root / SETTINGS).exists():
        problems += settings_problems((root / SETTINGS).read_text())
    if (root / TASKS).exists():
        problems += tasks_problems((root / TASKS).read_text())
    if (root / HOOK_CONFIG).exists():
        problems += hook_config_problems((root / HOOK_CONFIG).read_text())
    return problems


def settings_problems(text: str) -> list[str]:
    """Hook events off the allow-list, and hook commands that are not one project hook script."""
    settings = cast("dict[str, object]", json.loads(text))
    hooks = cast("dict[str, list[dict[str, object]]]", settings.get("hooks", {}))
    problems: list[str] = []
    for event, matchers in hooks.items():
        if event not in HOOK_EVENTS:
            allowed = ", ".join(HOOK_EVENTS)
            problems.append(
                f"{SETTINGS}: hook event `{event}` is not on the allow-list ({allowed})"
            )
        for matcher in matchers:
            for hook in cast("list[dict[str, object]]", matcher.get("hooks", [])):
                command = str(hook.get("command", ""))
                if hook.get("type") != "command" or not HOOK_COMMAND.fullmatch(command):
                    where = '"$CLAUDE_PROJECT_DIR"/.claude/hooks/'
                    problems.append(
                        f"{SETTINGS}: hook command `{command}` must be one script under {where}"
                    )
    return problems


def tasks_problems(text: str) -> list[str]:
    """A problem when any task runs on folder open."""
    if FOLDER_OPEN.search(text):
        return [f"{TASKS}: a task runs on `folderOpen`; tasks run only when started"]
    return []


def hook_config_problems(text: str) -> list[str]:
    """Hook entries off the allow-list, and remote revisions that are not a full commit id."""
    problems: list[str] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if entry := ENTRY.match(line):
            command = entry.group(1)
            allowed = any(command == e or command.startswith(f"{e} ") for e in HOOK_ENTRIES)
            if not allowed or SHELL_CHARACTERS & set(command):
                problems.append(
                    f"{HOOK_CONFIG}:{number}: entry `{command}` is not the gate or a tool it runs"
                )
        if (rev := REV.match(line)) and not FULL_COMMIT.fullmatch(rev.group(1)):
            pinned = f"`rev: {rev.group(1)}` must be a full 40-character commit id"
            problems.append(f"{HOOK_CONFIG}:{number}: {pinned}")
    return problems
