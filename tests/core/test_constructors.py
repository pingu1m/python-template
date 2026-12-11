"""Every value in the core is built through its constructor, so its checks always run.

A `NewType` is erased at runtime: `CommandId(-1)` would be a plain `-1` that no check ever saw. A
constrained value is a class that validates in `__post_init__`; this scan keeps `NewType`, and the
`object.__setattr__` and `__new__` tricks that skip `__init__`, out of `src/ledger/core`.
"""

import ast
from pathlib import Path

CORE = Path(__file__).resolve().parents[2] / "src" / "ledger" / "core"
"""The functional core's source directory."""

BYPASSES = frozenset({"NewType", "__setattr__", "__new__"})
"""Names that make a value without running its class's checks."""


def constructor_bypasses(source: str) -> list[str]:
    """Return each use of a bypass name in `source`, as `name:line`."""
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        match node:
            case ast.Name(id=name) | ast.Attribute(attr=name) | ast.alias(name=name):
                if name in BYPASSES:
                    found.append(f"{name}:{node.lineno}")
            case _:
                pass
    return found


def test_the_scan_finds_a_newtype_and_a_setattr() -> None:
    source = (
        "from typing import NewType\n"
        'Id = NewType("Id", int)\n'
        'object.__setattr__(amount, "minor_units", -1)\n'
    )
    assert constructor_bypasses(source) == ["NewType:1", "NewType:2", "__setattr__:3"]


def test_the_scan_ignores_ordinary_names() -> None:
    assert constructor_bypasses("new_type = 1\nsetattr_count = new_type\n") == []


def test_the_core_builds_every_value_through_its_constructor() -> None:
    found = {
        str(path.relative_to(CORE)): uses
        for path in sorted(CORE.rglob("*.py"))
        if (uses := constructor_bypasses(path.read_text(encoding="utf-8")))
    }
    assert found == {}
