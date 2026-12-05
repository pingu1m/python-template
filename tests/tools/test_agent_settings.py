"""`.claude/settings.json` protects what `AGENTS.md` promises.

Claude Code checks `Edit` and `Write` separately, so a path denied only for `Edit` can still be
overwritten whole. These tests keep the two lists in step and every protected path behind both.
"""

import json
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parents[2]
"""The repository root."""

NO_GO_HEADING = "## No-go zones"
"""The `AGENTS.md` section listing the paths only a human changes; settings must deny them."""

OWNER_APPROVED_HEADING = "## Owner-approved zones"
"""The `AGENTS.md` section listing the paths an agent edits only after asking."""


def permission_list(name: str) -> list[str]:
    """One permission list of `.claude/settings.json`, such as `"deny"`."""
    settings = cast("dict[str, dict[str, list[str]]]", json.loads(_read(".claude/settings.json")))
    return settings["permissions"][name]


def section_paths(agents: str, heading: str) -> list[str]:
    """The backticked tokens without spaces in one `AGENTS.md` section: file and directory names."""
    section = agents[agents.index(heading) + len(heading) :]
    section = section.split("\n## ", 1)[0]
    return [token for token in section.split("`")[1::2] if " " not in token]


def pattern(path: str) -> str:
    """The permission pattern for a repository path; a trailing `/` means the whole directory."""
    return f"./{path}**" if path.endswith("/") else f"./{path}"


def _read(relative: str) -> str:
    return (ROOT / relative).read_text()


def test_every_no_go_path_is_denied_for_edit_and_write() -> None:
    deny = permission_list("deny")
    paths = section_paths(_read("AGENTS.md"), NO_GO_HEADING)
    assert ".github/" in paths, paths
    missing = [
        f"{tool}({pattern(path)})"
        for path in paths
        for tool in ("Edit", "Write")
        if f"{tool}({pattern(path)})" not in deny
    ]
    assert missing == []


def test_every_owner_approved_path_asks_for_edit_and_write() -> None:
    ask = permission_list("ask")
    paths = [
        path
        for path in section_paths(_read("AGENTS.md"), OWNER_APPROVED_HEADING)
        if (ROOT / path).exists()
    ]
    assert "tests/laws.py" in paths, paths
    missing = [
        f"{tool}({pattern(path)})"
        for path in paths
        for tool in ("Edit", "Write")
        if f"{tool}({pattern(path)})" not in ask
    ]
    assert missing == []


def test_every_edit_rule_has_a_matching_write_rule() -> None:
    for name in ("ask", "deny"):
        entries = permission_list(name)
        unmatched = [
            entry
            for entry in entries
            if entry.startswith("Edit(") and entry.replace("Edit(", "Write(", 1) not in entries
        ]
        assert unmatched == [], name


def test_section_paths_skip_commands_and_mark_directories() -> None:
    agents = (
        "## No-go zones\n\n- `uv.toml`, `.github/`.\n- Merging (`gh pr merge`).\n\n## Git\n- `x`\n"
    )
    assert section_paths(agents, NO_GO_HEADING) == ["uv.toml", ".github/"]
    assert pattern(".github/") == "./.github/**"
