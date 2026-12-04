"""Write `target/evidence/evidence.json`: the gate results bound to the exact commit.

The record names the commit and tree, the Python and uv versions, the lockfile and the git ids of
the human-owned policy files. CI uploads it and, on public repositories, signs it with an artifact
attestation; a merge controller checks it instead of trusting a green badge. The format is the
`python-pr-evidence/v1-lite` subset of the schema in docs/trusted-merge.md.
"""

import json
import platform
import subprocess
from pathlib import Path

SCHEMA = "python-pr-evidence/v1-lite"
"""The evidence format; the Rust template writes `rust-pr-evidence/v1-lite` with the same fields."""

POLICY_PATHS = [
    "contracts",
    "specs",
    ".importlinter",
    "pyrightconfig.json",
    "ruff.toml",
    "uv.toml",
    "pyproject.toml",
    "tools",
    "tests/laws.py",
    "verification",
    ".claude",
    ".github",
]
"""Human-owned paths whose exact content the evidence records."""


def write(root: Path, results: list[tuple[str, bool, float]]) -> Path:
    """Write the evidence file for `results` (name, passed, seconds) and return its path."""
    passed = all(ok for _, ok, _ in results)
    record = {
        "schema": SCHEMA,
        "change": {
            "commit": _git(root, "rev-parse", "HEAD"),
            "tree": _git(root, "rev-parse", "HEAD^{tree}"),
            "dirty": bool(_git(root, "status", "--porcelain")),
        },
        "environment": {
            "python": platform.python_version(),
            "uv": _output(root, "uv", "--version"),
            "uv_lock": _git(root, "hash-object", "uv.lock"),
        },
        "policy": {path: _git(root, "rev-parse", f"HEAD:{path}") for path in POLICY_PATHS},
        "gates": [
            {"name": name, "result": "passed" if ok else "failed", "seconds": round(seconds, 1)}
            for name, ok, seconds in results
        ],
        "result": "passed" if passed else "failed",
    }
    path = root / "target" / "evidence" / "evidence.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    _ = path.write_text(json.dumps(record, indent=2) + "\n")
    return path


def _git(root: Path, *args: str) -> str:
    return _output(root, "git", *args)


def _output(root: Path, *command: str) -> str:
    """Run a command and return its trimmed stdout, or "" when it fails or is missing."""
    try:
        done = subprocess.run(command, cwd=root, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""
