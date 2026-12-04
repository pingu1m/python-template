"""The core's purity, where Import Linter can't see.

Import Linter checks `import` statements. A call such as `__import__("os")` loads a module without
one, so it never reaches the import graph; this scan closes that gap for `src/ledger/core`.
"""

import ast
from pathlib import Path

CORE = Path(__file__).resolve().parents[2] / "src" / "ledger" / "core"
"""The functional core's source directory."""

DYNAMIC_LOADERS = frozenset({"__import__", "exec", "eval", "compile"})
"""Builtins that load or run code without an import statement the contracts could check."""


def dynamic_loader_calls(source: str) -> list[str]:
    """Return each use of a dynamic loader in `source`, as `name:line`."""
    return [
        f"{node.id}:{node.lineno}"
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Name) and node.id in DYNAMIC_LOADERS
    ]


def test_the_scan_finds_a_dynamic_import() -> None:
    assert dynamic_loader_calls('module = __import__("os")\n') == ["__import__:1"]


def test_the_scan_ignores_ordinary_names() -> None:
    assert dynamic_loader_calls("evaluated = 1\nimported = evaluated\n") == []


def test_the_core_loads_no_code_dynamically() -> None:
    found = {
        str(path.relative_to(CORE)): calls
        for path in sorted(CORE.rglob("*.py"))
        if (calls := dynamic_loader_calls(path.read_text(encoding="utf-8")))
    }
    assert found == {}
