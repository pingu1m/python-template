"""Write the evidence files: what was checked, bound to the exact commit.

`target/evidence/evidence.json` holds the gate results, the commit and tree, the Python and uv
versions, the lockfile and the git ids of the human-owned policy files. The format is the
`python-pr-evidence/v1-lite` subset of the schema in docs/trusted-merge.md.

`target/evidence/bundle.json` is written by CI's last job: the gate's evidence file plus the result
of every other CI job for the same commit. CI uploads both and, on public repositories, signs them
with artifact attestations; a merge controller checks them instead of trusting a green badge.
"""

import hashlib
import json
import platform
import subprocess
from pathlib import Path
from typing import cast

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
    "evals",
    "tests/conftest.py",
    ".claude",
    ".github",
    "_typos.toml",
    ".python-version",
    "AGENTS.md",
    "CLAUDE.md",
    ".mcp.json",
    ".codex",
    ".gemini",
    ".cursor",
    ".vscode",
    "renovate.json",
    ".pre-commit-config.yaml",
    "migrations",
    "copier.yml",
]
"""Human-owned paths whose exact content the evidence records; an absent path records ""."""

BUNDLE_SCHEMA = "python-pr-evidence-bundle/v1-lite"
"""The format of the bundle CI's last job writes from every job's result."""

REQUIRED_JOBS = frozenset({"gate"})
"""Jobs that must succeed on every event for the bundle to pass (the required checks)."""

FORMAL_MODEL = "verification/lean-model"
"""The Lean model, in projects made with Copier's `formal_model`; its job is then required too."""

FORMAL_MODEL_JOB = "lean"
"""The CI job that builds the Lean model and runs the differential test against it."""

ADVISORY_JOBS = frozenset({"crosshair"})
"""Jobs recorded in the bundle that never fail it: symbolic search is bug-finding, not a gate."""

PASSING_RESULTS = frozenset({"success", "skipped"})
"""GitHub job results that don't fail the bundle; `mutants` is skipped outside pull requests."""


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


def write_bundle(root: Path, gate_evidence: Path, jobs: dict[str, str]) -> tuple[Path, list[str]]:
    """Write the bundle of the gate's evidence file and every CI job's result.

    `jobs` maps a job name to its GitHub result (`success`, `failure`, `cancelled`, `skipped`).
    Return the bundle's path and why it fails (empty when it passes).
    """
    commit = _git(root, "rev-parse", "HEAD")
    gate = _gate_record(gate_evidence)
    problems = bundle_problems(commit, gate, jobs, required_jobs(root))
    record = {
        "schema": BUNDLE_SCHEMA,
        "change": {"commit": commit, "tree": _git(root, "rev-parse", "HEAD^{tree}")},
        "gate_evidence": gate,
        "jobs": [{"name": name, "result": jobs[name]} for name in sorted(jobs)],
        "problems": problems,
        "result": "failed" if problems else "passed",
    }
    path = root / "target" / "evidence" / "bundle.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    _ = path.write_text(json.dumps(record, indent=2) + "\n")
    return path, problems


def required_jobs(root: Path) -> frozenset[str]:
    """The jobs that must succeed: `REQUIRED_JOBS`, plus the Lean job where the model exists."""
    if (root / FORMAL_MODEL).is_dir():
        return REQUIRED_JOBS | {FORMAL_MODEL_JOB}
    return REQUIRED_JOBS


def bundle_problems(
    commit: str,
    gate: dict[str, object] | None,
    jobs: dict[str, str],
    required: frozenset[str] = REQUIRED_JOBS,
) -> list[str]:
    """Return why a bundle fails: a missing or mismatched gate record, or a job that didn't pass."""
    problems: list[str] = []
    if gate is None:
        problems.append("the gate's evidence file is missing")
    elif gate.get("commit") != commit or gate.get("result") != "passed":
        problems.append("the gate's evidence is for another commit or did not pass")
    problems += [f"required job `{name}` has no result" for name in sorted(required - set(jobs))]
    for name, result in sorted(jobs.items()):
        unmet = name in required and result != "success"
        failed = name not in ADVISORY_JOBS and result not in PASSING_RESULTS
        if unmet or failed:
            problems.append(f"job `{name}` result is `{result}`")
    return problems


def _gate_record(path: Path) -> dict[str, object] | None:
    """The gate evidence's digest, commit and result, or None when the file is missing."""
    if not path.is_file():
        return None
    data = path.read_bytes()
    record = cast("dict[str, object]", json.loads(data))
    change = cast("dict[str, object]", record.get("change", {}))
    return {
        "sha256": hashlib.sha256(data).hexdigest(),
        "commit": change.get("commit"),
        "result": record.get("result"),
    }


def _git(root: Path, *args: str) -> str:
    return _output(root, "git", *args)


def _output(root: Path, *command: str) -> str:
    """Run a command and return its trimmed stdout, or "" when it fails or is missing."""
    try:
        done = subprocess.run(command, cwd=root, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""
