"""The project's one gate command. Standard library only, like the Rust template's `xtask`.

    uv run python -m tools.gate ci             every gate, stop at the first failure
    uv run python -m tools.gate evidence       every gate, write target/evidence/evidence.json
    uv run python -m tools.gate fast           the cheap gates and the tests, stop at the first
                                               failure: what the Stop hook and pre-push run
    uv run python -m tools.gate tidy           file size, suppressions, comments, guard config,
                                               doc paths, invisible characters, cheap-tier plans
    uv run python -m tools.gate spec-evidence  every invariant in specs/ names evidence that exists
                                               (missing evidence of a draft spec or a `pending:`
                                               row is pending)
    uv run python -m tools.gate spec-ears      every requirement row in specs/ is one EARS sentence;
                                               open questions are few, and none once approved
    uv run python -m tools.gate mutants [BASE] mutation-test the source files changed since BASE,
                                               uncommitted changes included; all of them without
    uv run python -m tools.gate bundle FILE JOB=RESULT...
                                               CI's last job: bundle the gate evidence FILE with
                                               every job's result into target/evidence/bundle.json

Local runs and CI share the one list in `GATES`, so they can't drift apart.
"""

import os
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from tools import evidence, spec_ears, spec_evidence, tidy

ROOT = Path(__file__).resolve().parent.parent
"""The repository root."""

BIN = Path(sys.executable).parent
"""The virtual environment's scripts: the gate runs the locked tool versions, not PATH's."""


def run_program(command: list[str], root: Path = ROOT) -> list[str]:
    """Run one tool from the environment; return a problem line if it failed."""
    program = BIN / command[0]
    if not program.exists():
        return [f"{command[0]} is not installed; run `uv sync --locked`"]
    status = subprocess.run([str(program), *command[1:]], cwd=root, check=False).returncode
    return [] if status == 0 else [f"`{' '.join(command)}` exited with {status}"]


def audit(root: Path) -> list[str]:
    """Check every locked dependency, in every group, against the advisory databases."""
    uv = shutil.which("uv")
    if uv is None:
        return ["uv is not on PATH"]
    requirements = root / "target" / "requirements-audit.txt"
    requirements.parent.mkdir(parents=True, exist_ok=True)
    export = [uv, "export", "--locked", "--all-groups", "--no-emit-project", "--quiet"]
    exported = subprocess.run([*export, "--output-file", str(requirements)], cwd=root, check=False)
    if exported.returncode != 0:
        return [f"`uv export` exited with {exported.returncode}"]
    flags = ["--strict", "--disable-pip", "--require-hashes", "--progress-spinner", "off"]
    return run_program(["pip-audit", *flags, "--requirement", str(requirements)], root)


ALLOWED_LICENCES = (
    "MIT",
    "Apache-2.0",
    "Apache-2.0 WITH LLVM-exception",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "ISC",
    "Zlib",
    "Unicode-3.0",
    "0BSD",
    "PSF-2.0",
)
"""The licence allow-list, as SPDX ids; the Rust and TypeScript templates use the same list."""

LICENCE_CLASSIFIERS = (
    "MIT License",
    "Apache Software License",
    "BSD License",
    "ISC License (ISCL)",
    "Python Software Foundation License",
)
"""PyPI classifier names for licences on the allow-list: many packages declare only these."""

LICENCE_EXCEPTIONS = {
    "certifi": "MPL-2.0; Mozilla's CA bundle, used unmodified by requests (pip-audit)",
    "hypothesis": "MPL-2.0; the property-testing engine, a dev tool never shipped",
    "packaging": "`Apache-2.0 OR BSD-2-Clause`, both allowed; the tool reads it as one name",
    "protobuf": "BSD-3-Clause, allowed, declared as `3-Clause BSD License` (OpenTelemetry's OTLP)",
    "psycopg": "LGPL-3.0-only; the PostgreSQL driver, used unmodified as a separate library",
    "psycopg-binary": "LGPL-3.0-only; psycopg's bundled libpq build, used unmodified",
}
"""Owner-approved packages outside the allow-list, each with its licence and the reason."""


def licences(root: Path) -> list[str]:
    """Check the licence of every installed package against the allow-list."""
    allowed = ";".join((*ALLOWED_LICENCES, *LICENCE_CLASSIFIERS))
    command = ["pip-licenses", "--summary", f"--allow-only={allowed}"]
    return run_program([*command, "--ignore-packages", *LICENCE_EXCEPTIONS], root)


def check_specs(root: Path) -> list[str]:
    """Run spec-evidence; print what drafts and pending rows still wait for, return the failures."""
    found = spec_evidence.review(root)
    for line in found.pending:
        say(f"pending: {line}")
    return found.problems


def replay_check(root: Path) -> list[str]:
    """Run `replay-check` on the scenarios and event corpus of every spec that is not a draft."""
    paths, problems = replay_check_paths(root)
    return problems or run_program(["python", "-m", "ledger", "replay-check", *paths], root)


DRAFT_CORPUS_HINT = (
    "keep a released spec approved and mark its new rows `pending:`"
    " (docs/spec-governance.md#changing-an-approved-spec)"
)
"""What to do instead of setting a released spec back to draft, which would skip its histories."""


def replay_check_paths(root: Path) -> tuple[list[str], list[str]]:
    """The histories of every spec that is not a draft, and a problem for each that has none.

    A spec's histories are the `.scenario` files in `contracts/<spec>/` and each version folder in
    `contracts/events/<spec>/`; a `*.scenario.pending` file waits for the spec's next version. A
    spec that is not a draft must have scenarios, so approving a spec can't skip its replay; with no
    spec outside draft there is nothing to check, which also fails. A draft must have no corpus:
    stored events come with the code that writes them, and a released spec changes by `pending:`
    rows while it stays approved, so its histories are never skipped.
    """
    paths: list[str] = []
    problems: list[str] = []
    for spec in spec_evidence.spec_files(root):
        folder = f"contracts/{spec.stem}/"
        corpus = root / "contracts" / "events" / spec.stem
        versions = sorted(path for path in corpus.glob("*") if path.is_dir())
        if spec_evidence.spec_status(spec.read_text()) == spec_evidence.DRAFT:
            if versions:
                where = f"specs/{spec.name} is a draft but `contracts/events/{spec.stem}/`"
                problems.append(f"{where} holds a corpus; {DRAFT_CORPUS_HINT}")
            continue
        scenarios = sorted((root / folder).glob("*.scenario"))
        if not scenarios:
            problems.append(
                f"specs/{spec.name} is not a draft, so `{folder}` must hold its scenarios"
            )
        paths += [str(path.relative_to(root)) for path in (*scenarios, *versions)]
    if not paths and not problems:
        problems.append("no spec outside draft, so there is nothing to replay-check")
    return paths, problems


def check_workflows(root: Path) -> list[str]:
    """Run zizmor on the workflows; a `delivery` prototype project has none (docs/dev-flow.md)."""
    if tidy.is_prototype(root) and not (root / ".github" / "workflows").exists():
        return []
    return run_program(["zizmor", "--offline", ".github/workflows"], root)


GATES: list[tuple[str, list[str] | Callable[[Path], list[str]]]] = [
    ("format", ["ruff", "format", "--check", "."]),
    ("lint", ["ruff", "check", "."]),
    ("types", ["basedpyright"]),
    ("imports", ["lint-imports", "--no-logo"]),
    ("test", ["pytest"]),
    ("typos", ["typos"]),
    ("tidy", tidy.check),
    ("spec-evidence", check_specs),
    ("spec-ears", spec_ears.check),
    (
        "openapi",
        ["python", "-m", "ledger.http.openapi", "--check", "contracts/api/ledger.openapi.json"],
    ),
    ("replay-check", replay_check),
    ("workflows", check_workflows),
    ("licences", licences),
    ("audit", audit),
]
"""Every gate, in the order CI runs them: cheap and local first, the network-bound audit last."""

FAST = ("lint", "types", "imports", "test", "tidy", "spec-evidence")
"""The gates the agent's Stop hook and the pre-push git hook run: local, no network, seconds."""

SINGLE_CHECKS: dict[str, Callable[[Path], list[str]]] = {
    "tidy": tidy.check,
    "spec-evidence": check_specs,
    "spec-ears": spec_ears.check,
}
"""The structural checks the gate also runs one at a time."""

USAGE = (__doc__ or "").split("\n\n")[1]
"""The command list from this module's docstring."""


@dataclass(frozen=True, slots=True)
class GateResult:
    """The outcome of one gate."""

    name: str
    passed: bool
    seconds: float


def run_all(*, stop_at_first_failure: bool, only: tuple[str, ...] = ()) -> list[GateResult]:
    """Run the gates in order, or only those named in `only`; return the result of each that ran."""
    results: list[GateResult] = []
    for name, check in GATES:
        if only and name not in only:
            continue
        say(f"== {name}")
        started = time.monotonic()
        problems = check(ROOT) if callable(check) else run_program(check)
        for problem in problems:
            say(f"!! {problem}")
        results.append(GateResult(name, not problems, time.monotonic() - started))
        if problems and stop_at_first_failure:
            break
    return results


TEST_DATABASE_VARIABLE = "TEST_DATABASE_URL"
"""The database the store tests use (`tests/postgres.py`; a test keeps the two names equal)."""


def changed_sources(base: str | None, root: Path = ROOT) -> list[Path]:
    """The Python files under src/ that differ from the merge base with `base`; all without one.

    The working tree counts, committed or not, and so do new untracked files, so a local run
    before committing tests the change. A file only moved, with its content unchanged, does not
    count: renaming a package must not re-test every module it already tested.
    """
    untracked = _git(root, "ls-files", "--others", "--exclude-standard", "--", "src/")
    if base is None:
        paths = _git(root, "ls-files", "--", "src/").splitlines()
    else:
        merge_base = _git(root, "merge-base", base, "HEAD").strip()
        diff = _git(root, "diff", "--name-status", "-M", merge_base, "--", "src/")
        paths = [line.split("\t")[-1] for line in diff.splitlines() if not line.startswith("R100")]
    paths += untracked.splitlines()
    return [Path(path) for path in paths if path.endswith(".py") and (root / path).exists()]


def _git(root: Path, *args: str) -> str:
    """Git's stdout; a failing git command stops the run with git's own message."""
    return subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=True
    ).stdout


def mutants(base: str | None) -> list[str]:
    """Mutation-test the modules under src/ changed since `base` (all without); report survivors."""
    patterns = [module_pattern(path) for path in changed_sources(base)]
    if not patterns:
        say("mutants: no source file changed")
        return []
    say(f"mutants: {' '.join(patterns)}")
    if not os.environ.get(TEST_DATABASE_VARIABLE):
        say(f"mutants: {TEST_DATABASE_VARIABLE} is unset; code only database tests reach shows")
        say("  `no tests` (CI's mutants job sets it; docs/persistence.md#migrations)")
    mutmut = str(BIN / "mutmut")
    _ = subprocess.run([mutmut, "run", *patterns], cwd=ROOT, check=True)
    results = subprocess.run(
        [mutmut, "results"], cwd=ROOT, capture_output=True, text=True, check=True
    )
    bad = [line.strip() for line in results.stdout.splitlines() if is_unkilled(line, patterns)]
    return [f"{line}  (inspect with `mutmut show <name>`)" for line in bad]


def module_pattern(path: Path) -> str:
    """Map `src/ledger/core/money.py` to the mutant-name glob `ledger.core.money.*`."""
    parts = path.with_suffix("").parts[1:]
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts) + ".*"


def is_unkilled(line: str, patterns: list[str]) -> bool:
    """Whether a `mutmut results` line is a mutant of a changed module that the tests missed."""
    name, _, status = line.strip().partition(": ")
    in_scope = any(name.startswith(pattern.removesuffix("*")) for pattern in patterns)
    return in_scope and status in {"survived", "no tests", "timeout", "suspicious"}


def bundle(gate_evidence: Path, job_results: list[str]) -> list[str]:
    """Write the evidence bundle from `name=result` pairs; return why it fails, if it does."""
    jobs = {name: result for name, _, result in (pair.partition("=") for pair in job_results)}
    path, problems = evidence.write_bundle(ROOT, gate_evidence, jobs)
    say(f"evidence: wrote {path.relative_to(ROOT)}")
    return problems


def say(line: str) -> None:
    """Print one progress line."""
    _ = sys.stdout.write(line + "\n")
    _ = sys.stdout.flush()


def main(argv: list[str]) -> int:
    """Run the command named in `argv` and return the process exit code."""
    command = argv[0] if argv else ""
    if command in {"ci", "evidence", "fast"}:
        only = FAST if command == "fast" else ()
        results = run_all(stop_at_first_failure=command != "evidence", only=only)
        if command == "evidence":
            path = evidence.write(ROOT, [(r.name, r.passed, r.seconds) for r in results])
            say(f"evidence: wrote {path.relative_to(ROOT)}")
        failed = [result.name for result in results if not result.passed]
        problems = [f"failed gates: {', '.join(failed)}"] if failed else []
    elif command in SINGLE_CHECKS:
        problems = SINGLE_CHECKS[command](ROOT)
    elif command == "mutants":
        problems = mutants(argv[1] if argv[1:] else None)
    elif command == "bundle" and argv[1:]:
        problems = bundle(Path(argv[1]), argv[2:])
    else:
        say(USAGE)
        return 0 if command in {"", "--help", "-h"} else 2
    for problem in problems:
        _ = sys.stderr.write(f"gate {command}: {problem}\n")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
