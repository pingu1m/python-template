"""The gate's own checks: each rule fires on a bad example and stays quiet on a good one."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests import postgres
from tools import gate, spec_evidence, tidy

ROOT = Path(__file__).resolve().parents[2]
"""The repository root."""

MARK = "TO" + "DO"
"""Split so the to-do rule does not fire on this file."""

GUARD_FILES = sorted({path for path, _, _ in tidy.REQUIRED_LINES})
"""The config files whose guard lines tidy requires."""

SPEC_HEADER = "| Id | Invariant | Evidence |\n|---|---|---|\n"
"""The header of an invariant table, as spec-evidence reads it."""

REPLAY_ROW = "| `replay-matches` | replay equals state | `test_replay` |\n"
"""An invariant row whose evidence exists in the scratch repository."""


@pytest.mark.parametrize(
    ("source", "problem"),
    [
        pytest.param("# x = compute(y)\n", "commented-out code", id="commented-out assignment"),
        pytest.param("# if ready:\n#     go()\n", "commented-out code", id="commented-out block"),
        pytest.param("x = 1  # noqa: E501\n", "suppression without a reason", id="bare noqa"),
        pytest.param("# ruff: noqa\n", "file-level checker switch", id="file-level noqa"),
        pytest.param("# pyright: basic\n", "file-level checker switch", id="pyright mode"),
        pytest.param(f"# {MARK}: later\n", "to-do marker without an issue", id="to-do"),
        pytest.param("# Added a cache here.\n", "change history", id="history comment"),
        pytest.param("LIMIT = 3\n", "constant without a docstring", id="bare constant"),
    ],
)
def test_tidy_rejects(source: str, problem: str) -> None:
    problems = tidy.check_text("example.py", source)
    assert any(problem in line for line in problems), problems


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("# The store is append-only, so a retry can't reorder events.\n", id="prose"),
        pytest.param("# fallthrough\n", id="single word"),
        pytest.param("x = 1  # noqa: E501 -- a URL that can't be split\n", id="noqa with reason"),
        pytest.param(
            "x = y._z  # pyright: ignore[reportPrivateUsage] -- no public getter\n",
            id="pyright line ignore with reason",
        ),
        pytest.param(f"# {MARK}(#12): drop once the store is persistent\n", id="to-do with issue"),
        pytest.param('LIMIT = 3\n"""Why three."""\n', id="documented constant"),
        pytest.param('"""# x = 1 is only text in a docstring."""\n', id="docstring"),
    ],
)
def test_tidy_accepts(source: str) -> None:
    assert tidy.check_text("example.py", source) == []


@pytest.mark.parametrize(
    ("shown", "source", "problem"),
    [
        pytest.param("tests/a.py", "assert True\n", "always true", id="assert True"),
        pytest.param("tests/a.py", "assert 1, 'x'\n", "always true", id="assert constant"),
        pytest.param("tests/a.py", "assert x == x\n", "always true", id="same both sides"),
        pytest.param("tests/a.py", "assert f(y) is f(y)\n", "always true", id="same call"),
        pytest.param("tests/a.py", "assert (a, b)\n", "always true", id="non-empty tuple"),
        pytest.param(
            "tests/core/a.py", "from unittest import mock\n", "mock in a core test", id="mock"
        ),
        pytest.param(
            "tests/core/a.py", "import unittest.mock\n", "mock in a core test", id="import mock"
        ),
        pytest.param(
            "tests/core/a.py", "def test_x(mocker): ...\n", "mock in a core test", id="mocker"
        ),
    ],
)
def test_tidy_rejects_weak_tests(shown: str, source: str, problem: str) -> None:
    problems = tidy.check_text(shown, source)
    assert any(problem in line for line in problems), problems


@pytest.mark.parametrize(
    ("shown", "source"),
    [
        pytest.param("tests/a.py", "assert x == y\n", id="two sides"),
        pytest.param("tests/a.py", "assert not x\n", id="negation"),
        pytest.param("tests/a.py", "assert x < x + 1\n", id="different expressions"),
        pytest.param("tests/a.py", "assert False, 'unreachable'\n", id="assert False"),
        pytest.param("tests/shell/a.py", "from unittest import mock\n", id="mock at the shell"),
        pytest.param("src/a.py", "assert x == x\n", id="outside tests"),
    ],
)
def test_tidy_accepts_real_checks(shown: str, source: str) -> None:
    assert tidy.check_text(shown, source) == []


def test_the_repository_is_tidy() -> None:
    assert tidy.check(ROOT) == []


def test_spec_rows_are_read_from_the_evidence_column() -> None:
    table = "| Id | Invariant | Evidence |\n|---|---|---|\n| `a` | x | test `t` and `b/c.md` |\n"
    assert spec_evidence.evidence_rows(table) == [("a", "test `t` and `b/c.md`")]


def test_an_edge_case_pinned_by_cell_and_a_non_functional_check_cell_are_evidence_too() -> None:
    table = (
        "| Case | Expected | Pinned by |\n|---|---|---|\n| zero | rejected | `test_zero` |\n\n"
        "| Target | Number | Check |\n|---|---|---|\n| latency | 50 ms | `ops/slo.yaml` |\n"
    )
    assert spec_evidence.evidence_rows(table) == [
        ("zero", "`test_zero`"),
        ("latency", "`ops/slo.yaml`"),
    ]


def test_every_spec_cites_evidence_that_exists() -> None:
    assert spec_evidence.check(ROOT) == []


def _scratch_repo(root: Path, spec_rows: str) -> Path:
    """A repository with one test, `test_replay`, and one spec with the given invariant rows."""
    (root / "tests").mkdir()
    _ = (root / "tests" / "test_a.py").write_text("def test_replay() -> None: ...\n")
    (root / "specs").mkdir()
    _ = (root / "specs" / "a.md").write_text(SPEC_HEADER + spec_rows)
    return root


def test_spec_evidence_passes_a_spec_whose_evidence_exists(tmp_path: Path) -> None:
    assert spec_evidence.check(_scratch_repo(tmp_path, REPLAY_ROW)) == []


@pytest.mark.parametrize(
    ("rows", "problem"),
    [
        pytest.param(REPLAY_ROW + "| `x` | rule | none yet |\n", "names no evidence", id="none"),
        pytest.param(
            REPLAY_ROW + "| `x` | rule | `test_gone` |\n", "`test_gone`, which does not", id="name"
        ),
        pytest.param(
            REPLAY_ROW + "| `x` | rule | `tests/gone.py` |\n", "`tests/gone.py`, which", id="path"
        ),
        pytest.param(
            "| `x` | rule | `test_replay` |\n", "missing the `replay-matches`", id="replay"
        ),
    ],
)
def test_spec_evidence_rejects_a_spec_without_real_evidence(
    tmp_path: Path, rows: str, problem: str
) -> None:
    problems = spec_evidence.check(_scratch_repo(tmp_path, rows))
    assert any(problem in line for line in problems), problems


def _copy_guard_files(root: Path) -> Path:
    for name in GUARD_FILES:
        _ = (root / name).write_text((ROOT / name).read_text())
    return root


def test_tidy_passes_the_guard_files_as_they_are(tmp_path: Path) -> None:
    assert tidy.check(_copy_guard_files(tmp_path)) == []


@pytest.mark.parametrize(
    ("path", "line"),
    [pytest.param(path, line, id=f"{path} {line}") for path, line, _ in tidy.REQUIRED_LINES],
)
def test_tidy_rejects_a_removed_guard_line(tmp_path: Path, path: str, line: str) -> None:
    guarded = _copy_guard_files(tmp_path) / path
    kept = [
        kept for kept in guarded.read_text().splitlines() if kept.split("  #")[0].strip() != line
    ]
    _ = guarded.write_text("\n".join(kept) + "\n")
    assert f"{path}: missing `{line}`" in "\n".join(tidy.check(tmp_path))


@pytest.mark.parametrize(
    "code_point",
    [
        pytest.param(0x200B, id="zero-width space"),
        pytest.param(0x200F, id="right-to-left mark"),
        pytest.param(0x202E, id="right-to-left override"),
        pytest.param(0x2066, id="left-to-right isolate"),
        pytest.param(0xFEFF, id="byte-order mark"),
        pytest.param(0x2060, id="word joiner"),
        pytest.param(0x2064, id="invisible plus"),
        pytest.param(0xE0001, id="language tag"),
        pytest.param(0xE0041, id="tag latin capital a"),
        pytest.param(0xE007F, id="cancel tag"),
    ],
)
def test_tidy_rejects_an_invisible_character(code_point: int) -> None:
    text = f"line one\nrun the gate{chr(code_point)} and stop\n"
    assert tidy.hidden_characters("AGENTS.md", text) == [
        f"AGENTS.md:2: invisible character U+{code_point:04X}; delete it"
    ]


def test_tidy_accepts_visible_unicode() -> None:
    assert tidy.hidden_characters("docs/a.md", "≤ 400 lines → split; café, naïve\n") == []


def test_tidy_finds_an_invisible_character_in_any_file(tmp_path: Path) -> None:
    (tmp_path / ".claude").mkdir()
    _ = (tmp_path / ".claude" / "settings.json").write_text(f'{{"hooks": "{chr(0x202E)}"}}\n')
    assert tidy.check_hidden_characters(tmp_path) == [
        ".claude/settings.json:1: invisible character U+202E; delete it"
    ]


def test_tidy_rejects_a_long_agents_file(tmp_path: Path) -> None:
    _ = (tmp_path / "AGENTS.md").write_text("rule\n" * (tidy.AGENTS_MAX_LINES + 1))
    assert f"AGENTS.md: over {tidy.AGENTS_MAX_LINES} lines" in "\n".join(tidy.check(tmp_path))


def test_spec_evidence_skips_the_spec_template(tmp_path: Path) -> None:
    root = _scratch_repo(tmp_path, REPLAY_ROW)
    _ = (root / "specs" / "_template.md").write_text(SPEC_HEADER + "| `R1` | x | `...` |\n")
    assert spec_evidence.check(root) == []


def test_the_import_contracts_run_before_the_tests() -> None:
    order = [name for name, _ in gate.GATES]
    assert order.index("imports") < order.index("test")


def test_changed_files_map_to_mutant_globs() -> None:
    assert gate.module_pattern(Path("src/ledger/core/money.py")) == "ledger.core.money.*"
    assert gate.module_pattern(Path("src/ledger/shell/__init__.py")) == "ledger.shell.*"
    assert gate.is_unkilled(
        "    ledger.core.money.x_f__mutmut_1: survived", ["ledger.core.money.*"]
    )
    assert not gate.is_unkilled("    ledger.cli.x_f__mutmut_1: survived", ["ledger.core.money.*"])
    assert not gate.is_unkilled(
        "    ledger.core.money.x_f__mutmut_2: killed", ["ledger.core.money.*"]
    )


def test_doc_paths_skip_code_blocks_commands_and_patterns() -> None:
    text = (
        "See `src/ledger/cli.py` and `docs/`.\n"
        "Run `uv run python -m tools.gate` on `src/*/core` or `src/<pkg>/core`.\n"
        "```bash\ncat `src/ghost.py`\n```\n"
    )
    assert tidy.doc_paths(text) == ["src/ledger/cli.py", "docs/"]


def test_tidy_reads_code_blocks_globs_and_plain_text_docs(tmp_path: Path) -> None:
    (tmp_path / "src" / "real").mkdir(parents=True)
    (tmp_path / "ops").mkdir()
    (tmp_path / "verification").mkdir()
    _ = (tmp_path / "src" / "real" / "a.py").write_text("")
    _ = (tmp_path / "verification" / "README.md").write_text(
        "`src/real/*.py` `src/gone/*.py`\n```bash\ncat src/real/a.py 'src/gone.py' ../x/y\n```\n"
    )
    _ = (tmp_path / "ops" / "slo.yaml").write_text("# owner of src/real/a.py and src/old.md.\n")
    assert tidy.check_doc_paths(tmp_path) == [
        "verification/README.md: `src/gone.py` does not exist; fix or drop the reference",
        "verification/README.md: `src/gone/*.py` matches no file; fix or drop the reference",
        "ops/slo.yaml: `src/old.md` does not exist; fix or drop the reference",
    ]


def test_tidy_rejects_a_doc_naming_a_missing_path(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "src" / "real").mkdir(parents=True)
    _ = (tmp_path / "AGENTS.md").write_text(
        "`src/real/` `src/gone.py` `target/out.json` `elsewhere/x` `/init`\n"
    )
    _ = (tmp_path / "docs" / "a.md").write_text("`docs/missing.md`\n")
    assert tidy.check_doc_paths(tmp_path) == [
        "AGENTS.md: `src/gone.py` does not exist; fix or drop the reference",
        "docs/a.md: `docs/missing.md` does not exist; fix or drop the reference",
    ]


def test_planned_paths_come_only_from_the_creates_and_deletes_sections() -> None:
    text = (
        "## Creates\n\n- `src/a.py`\n\n## Allowed files\n\n- `src/b.py`\n\n"
        "## Deletes\n\n- `src/c.py`\n- `tests/d.py`\n\n## Steps\n\n- `src/e.py`\n"
    )
    assert tidy.planned_paths(text) == ["src/a.py", "src/c.py", "tests/d.py"]


def test_a_plan_may_name_the_files_it_creates_or_deletes_and_nothing_else(tmp_path: Path) -> None:
    for folder in ("plans", "src", "docs"):
        (tmp_path / folder).mkdir()
    plan = (
        "## Creates\n\n- `src/new.py`\n\n## Deletes\n\n- `src/old.py`\n\n"
        "## Steps\n\nWrite `src/new.py`, delete `src/old.py`, edit `src/other.py`.\n"
        "```bash\ngit rm src/old.py\n```\n"
    )
    _ = (tmp_path / "plans" / "7-x.md").write_text(plan)
    _ = (tmp_path / "plans" / "8-y.md").write_text("Reuse `src/new.py`.\n")
    _ = (tmp_path / "docs" / "a.md").write_text("## Creates\n\n- `src/new.py`\n")
    assert tidy.check_doc_paths(tmp_path) == [
        "docs/a.md: `src/new.py` does not exist; fix or drop the reference",
        "plans/7-x.md: `src/other.py` does not exist; fix or drop the reference",
        "plans/8-y.md: `src/new.py` does not exist; fix or drop the reference",
    ]


def _git(root: Path, *args: str) -> None:
    _ = subprocess.run(  # noqa: S603 -- git on a temporary repository the test builds
        ["git", *args],  # noqa: S607 -- git from PATH, as the tidy check itself runs it
        cwd=root,
        check=True,
        capture_output=True,
    )


def _repo_with_history(root: Path) -> Path:
    """A git repository whose `main` holds one migration and one corpus file with its state."""
    _git(root, "init", "--quiet", "--initial-branch=main")
    _git(root, "config", "user.email", "test@example.invalid")
    _git(root, "config", "user.name", "test")
    (root / "migrations").mkdir()
    _ = (root / "migrations" / "0001.sql").write_text("CREATE TABLE a ();\n")
    corpus = root / "contracts" / "events" / "v1"
    corpus.mkdir(parents=True)
    _ = (corpus / "0001.json").write_text("{}\n")
    _ = (corpus / "expected-state.json").write_text('{"0001.json": {"balance": 1}}\n')
    _git(root, "add", "--all")
    _git(root, "commit", "--quiet", "--message", "base")
    return root


def test_append_only_accepts_new_files_and_new_expected_keys(tmp_path: Path) -> None:
    root = _repo_with_history(tmp_path)
    _ = (root / "migrations" / "0002.sql").write_text("CREATE TABLE b ();\n")
    _ = (root / "contracts" / "events" / "v1" / "0002.json").write_text("{}\n")
    state = '{"0001.json": {"balance": 1}, "0002.json": {"balance": 2}}\n'
    _ = (root / "contracts" / "events" / "v1" / "expected-state.json").write_text(state)
    assert tidy.check_append_only(root, "main") == []


@pytest.mark.parametrize(
    "change",
    [
        pytest.param("edit-migration", id="edited migration"),
        pytest.param("delete-corpus", id="deleted corpus file"),
        pytest.param("rename-migration", id="renamed migration"),
        pytest.param("change-expected", id="changed expected state"),
        pytest.param("drop-expected", id="dropped expected state"),
    ],
)
def test_append_only_rejects_changes_to_existing_files(tmp_path: Path, change: str) -> None:
    root = _repo_with_history(tmp_path)
    corpus = root / "contracts" / "events" / "v1"
    match change:
        case "edit-migration":
            _ = (root / "migrations" / "0001.sql").write_text("CREATE TABLE c ();\n")
        case "delete-corpus":
            (corpus / "0001.json").unlink()
        case "rename-migration":
            _ = (root / "migrations" / "0001.sql").rename(root / "migrations" / "0009.sql")
        case "change-expected":
            _ = (corpus / "expected-state.json").write_text('{"0001.json": {"balance": 9}}\n')
        case _:
            _ = (corpus / "expected-state.json").write_text("not json\n")
    problems = tidy.check_append_only(root, "main")
    assert problems, change
    assert all("append-only" in problem or "only gains keys" in problem for problem in problems)


def test_append_only_without_a_base_fails_only_in_ci(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo_with_history(tmp_path)
    monkeypatch.delenv("CI", raising=False)
    assert tidy.check_append_only(root, "no-such-branch") == []
    monkeypatch.setenv("CI", "true")
    assert tidy.check_append_only(root, "no-such-branch") == [
        "append-only: no merge base with `no-such-branch`"
    ]
    assert tidy.check_append_only(tmp_path / "migrations", "main") == []


def test_append_only_leaves_a_corpus_readme_editable(tmp_path: Path) -> None:
    root = _repo_with_history(tmp_path)
    _ = (root / "contracts" / "events" / "README.md").write_text("how the corpus works\n")
    _git(root, "add", "--all")
    _git(root, "commit", "--quiet", "--message", "readme")
    _git(root, "branch", "base")
    _ = (root / "contracts" / "events" / "README.md").write_text("rewritten\n")
    assert tidy.check_append_only(root, "base") == []
    assert tidy.is_append_only("migrations/README.md")


def _allow(root: Path, *entries: str) -> None:
    allowance = root / tidy.BOOTSTRAP_ALLOWANCE
    allowance.parent.mkdir(parents=True, exist_ok=True)
    _ = allowance.write_text("# owner-approved\n" + "".join(f"{entry}\n" for entry in entries))


def test_the_bootstrap_allowance_lets_listed_example_files_be_deleted(tmp_path: Path) -> None:
    root = _repo_with_history(tmp_path)
    (root / "migrations" / "0001.sql").unlink()
    for path in (root / "contracts" / "events" / "v1").iterdir():
        path.unlink()
    _allow(
        root,
        "migrations/0001.sql",
        "contracts/events/v1/0001.json",
        "contracts/events/v1/expected-state.json",
    )
    assert tidy.check_append_only(root, "main") == []


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        pytest.param("edit", "never written again", id="an edit stays refused"),
        pytest.param("rewrite", "never written again", id="a new file at a listed path"),
        pytest.param("unlisted", tidy.BOOTSTRAP_ALLOWANCE, id="an unlisted deletion stays refused"),
        pytest.param("folder", "append-only", id="a folder entry covers nothing"),
    ],
)
def test_the_bootstrap_allowance_covers_only_deleted_listed_paths(
    tmp_path: Path, change: str, problem: str
) -> None:
    root = _repo_with_history(tmp_path)
    _allow(root, "migrations/0001.sql")
    match change:
        case "edit":
            _ = (root / "migrations" / "0001.sql").write_text("CREATE TABLE c ();\n")
        case "rewrite":
            (root / "migrations" / "0001.sql").unlink()
            _ = (root / "migrations" / "0001.sql").write_text("CREATE TABLE mine ();\n")
        case "unlisted":
            (root / "migrations" / "0001.sql").unlink()
            (root / "contracts" / "events" / "v1" / "0001.json").unlink()
        case _:
            _allow(root, "migrations/0001.sql", "contracts/events/v1/")
            (root / "contracts" / "events" / "v1" / "0001.json").unlink()
    problems = tidy.check_append_only(root, "main")
    assert any(problem in line for line in problems), problems


def _draft(rows: str) -> str:
    return "- **Status:** draft\n\n" + SPEC_HEADER + rows


def test_a_draft_spec_reports_evidence_not_written_yet_as_pending(tmp_path: Path) -> None:
    root = _scratch_repo(tmp_path, REPLAY_ROW)
    rows = REPLAY_ROW + "| `x` | rule | `test_later` and `contracts/later.scenario` |\n"
    _ = (root / "specs" / "a.md").write_text(_draft(rows))
    found = spec_evidence.review(root)
    assert found.problems == []
    assert len(found.pending) == 2
    assert all("does not exist" in line for line in found.pending)


@pytest.mark.parametrize(
    ("status", "rows", "problem"),
    [
        pytest.param("approved", "| `x` | r | `test_later` |\n", "`test_later`", id="approved"),
        pytest.param("", "| `x` | r | `test_later` |\n", "`test_later`", id="no status"),
        pytest.param("draft", "| `x` | r | none |\n", "names no evidence", id="draft, none"),
    ],
)
def test_spec_evidence_stays_strict_outside_draft_pending(
    tmp_path: Path, status: str, rows: str, problem: str
) -> None:
    root = _scratch_repo(tmp_path, REPLAY_ROW)
    header = f"- **Status:** {status}\n\n" if status else ""
    _ = (root / "specs" / "a.md").write_text(header + SPEC_HEADER + REPLAY_ROW + rows)
    problems = spec_evidence.check(root)
    assert any(problem in line for line in problems), problems


def test_a_new_spec_cannot_pass_on_another_specs_evidence(tmp_path: Path) -> None:
    root = _scratch_repo(tmp_path, REPLAY_ROW)
    _ = (root / "specs" / "b.md").write_text(SPEC_HEADER + REPLAY_ROW)
    assert spec_evidence.check(root) == [
        "`test_replay` is cited by specs/a.md, specs/b.md; each spec needs its own evidence"
    ]


def test_evidence_defined_twice_is_ambiguous(tmp_path: Path) -> None:
    root = _scratch_repo(tmp_path, REPLAY_ROW)
    _ = (root / "tests" / "test_b.py").write_text("def test_replay() -> None: ...\n")
    problems = spec_evidence.check(root)
    assert any("defined 2 times" in line for line in problems), problems


def test_a_required_database_run_fails_instead_of_skipping() -> None:
    required = {postgres.REQUIRED_VARIABLE: "1"}
    url = {postgres.DATABASE_URL_VARIABLE: "postgresql://localhost/test"}
    assert postgres.missing_url_problem(required) is not None
    assert postgres.missing_url_problem({**required, **url}) is None
    assert postgres.missing_url_problem({}) is None
    assert postgres.required_run_problem(required, 0) is not None
    assert postgres.required_run_problem(required, 1) is None
    assert postgres.required_run_problem({}, 0) is None


def test_the_gate_and_the_fixtures_name_the_same_database_variable() -> None:
    assert gate.TEST_DATABASE_VARIABLE == postgres.DATABASE_URL_VARIABLE


@pytest.mark.skipif(
    not (ROOT / ".github" / "workflows" / "ci.yml").exists(),
    reason="a `delivery` prototype project has no CI workflow",
)
def test_store_integration_requires_the_database_and_mutants_does_not() -> None:
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    after_merge = (ROOT / ".github" / "workflows" / "verify-main.yml").read_text()
    store = workflow.split("\n  store-integration:\n")[1].split("\n  package:\n")[0]
    mutants = after_merge.split("\n  mutants:\n")[1].split("\n  promote:\n")[0]
    assert f"{postgres.DATABASE_URL_VARIABLE}: " in store
    assert f'{postgres.REQUIRED_VARIABLE}: "1"' in store
    assert f"{postgres.DATABASE_URL_VARIABLE}: " in mutants
    assert f"{postgres.REQUIRED_VARIABLE}: " not in mutants


@pytest.mark.skipif(
    not (ROOT / ".github" / "workflows" / "ci.yml").exists(),
    reason="a `delivery` prototype project has no CI workflow",
)
def test_mutation_testing_runs_after_the_merge_and_holds_nothing() -> None:
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    after_merge = (ROOT / ".github" / "workflows" / "verify-main.yml").read_text()
    assert "\n  mutants:\n" not in workflow
    assert after_merge.split("\n  promote:\n")[1].startswith("    needs: [ci]\n")


def _required_environment() -> dict[str, str]:
    """This process's environment with the database required and its URL unset."""
    environment = {
        key: value for key, value in os.environ.items() if key != postgres.DATABASE_URL_VARIABLE
    }
    environment[postgres.REQUIRED_VARIABLE] = "1"
    return environment


def test_a_required_run_without_a_database_fails() -> None:
    done = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "tests/test_replay_check.py",
        ],
        cwd=ROOT,
        env=_required_environment(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == pytest.ExitCode.TESTS_FAILED, done.stdout
    assert (
        f"{postgres.REQUIRED_VARIABLE} is set but {postgres.DATABASE_URL_VARIABLE}" in done.stdout
    )


def test_collecting_tests_with_the_database_required_passes() -> None:
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--collect-only", "tests/test_replay_check.py"],
        cwd=ROOT,
        env=_required_environment(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == pytest.ExitCode.OK, done.stdout + done.stderr


def _commit_all(root: Path, message: str) -> None:
    _git(root, "add", "--all")
    _git(root, "commit", "--quiet", "--message", message)


def test_mutants_scope_includes_uncommitted_work_and_skips_pure_moves(tmp_path: Path) -> None:
    root = _repo_with_history(tmp_path)
    (root / "src" / "pkg").mkdir(parents=True)
    _ = (root / "src" / "pkg" / "kept.py").write_text("A = 1\n")
    _ = (root / "src" / "pkg" / "edited.py").write_text("B = 2\n")
    _commit_all(root, "sources")
    _git(root, "branch", "base")
    _git(root, "mv", "src/pkg/kept.py", "src/pkg/moved.py")
    _commit_all(root, "pure move")
    _ = (root / "src" / "pkg" / "edited.py").write_text("B = 3\n")
    _ = (root / "src" / "pkg" / "new.py").write_text("C = 4\n")
    assert sorted(gate.changed_sources("base", root)) == [
        Path("src/pkg/edited.py"),
        Path("src/pkg/new.py"),
    ]
    assert sorted(gate.changed_sources(None, root)) == [
        Path("src/pkg/edited.py"),
        Path("src/pkg/moved.py"),
        Path("src/pkg/new.py"),
    ]


def test_tidy_checks_the_project_readme_only_in_the_template(tmp_path: Path) -> None:
    _ = (tmp_path / "copier.yml").write_text("owner:\n  type: str\n")
    _ = (tmp_path / "LICENSE").write_text("licence\n")
    readme = tmp_path / tidy.PROJECT_README
    missing = tidy.check_project_readme(tmp_path)
    _ = readme.write_text("# {{ project_name }}\n\n[a](LICENSE#top) [b](https://e.com) [c](#x)\n")
    clean = tidy.check_project_readme(tmp_path)
    _ = readme.write_text("# Template\n\nUse this template. See [gone](docs/gone.md).\n")
    problems = tidy.check_project_readme(tmp_path)
    (tmp_path / "copier.yml").unlink()
    assert missing == [f"{tidy.PROJECT_README}: must start with `{tidy.PROJECT_README_TITLE}`"]
    assert clean == []
    assert problems == [
        *missing,
        f'{tidy.PROJECT_README}: says "{tidy.TEMPLATE_BUTTON}"; projects are made with Copier',
        f"{tidy.PROJECT_README}: links to `docs/gone.md`, which does not exist",
    ]
    assert tidy.check_project_readme(tmp_path) == []


def test_project_readme_links_are_read_without_anchors_or_urls() -> None:
    text = "[a](docs/x.md#y) [b](https://e.com) [c](#here) [d](AGENTS.md) [e](/abs) [f](mailto:a)"
    assert tidy.relative_links(text) == ["docs/x.md", "AGENTS.md"]


def _spec(root: Path, name: str, status: str, *folders: str) -> None:
    """Write `specs/<name>.md` with the given status and create the given folders."""
    (root / "specs").mkdir(exist_ok=True)
    _ = (root / "specs" / f"{name}.md").write_text(f"- **Status:** {status}\n")
    for folder in folders:
        (root / folder).mkdir(parents=True, exist_ok=True)


def test_replay_check_reads_the_histories_of_every_spec_that_is_not_a_draft(
    tmp_path: Path,
) -> None:
    _spec(tmp_path, "kept", "approved", "contracts/events/kept/v2", "contracts/events/kept/v1")
    _spec(tmp_path, "planned", "draft", "contracts/planned")
    (tmp_path / "contracts" / "kept").mkdir()
    for name in ("b.scenario", "a.scenario", "notes.md"):
        _ = (tmp_path / "contracts" / "kept" / name).write_text("")
    _ = (tmp_path / "contracts" / "planned" / "a.scenario").write_text("")
    _ = (tmp_path / "specs" / "_template.md").write_text("- **Status:** approved\n")
    _ = (tmp_path / "contracts" / "events" / "kept" / "README.md").write_text("prose\n")
    assert gate.replay_check_paths(tmp_path) == (
        [
            "contracts/kept/a.scenario",
            "contracts/kept/b.scenario",
            "contracts/events/kept/v1",
            "contracts/events/kept/v2",
        ],
        [],
    )


@pytest.mark.parametrize("folder", ["contracts", "contracts/lost"])
def test_replay_check_fails_an_approved_spec_without_scenarios(tmp_path: Path, folder: str) -> None:
    _spec(tmp_path, "lost", "approved", folder)
    paths, problems = gate.replay_check_paths(tmp_path)
    assert paths == []
    assert problems == [
        "specs/lost.md is not a draft, so `contracts/lost/` must hold its scenarios"
    ]
    assert gate.replay_check(tmp_path) == problems


def test_replay_check_with_only_drafts_has_nothing_to_check_and_fails(tmp_path: Path) -> None:
    _spec(tmp_path, "planned", "draft", "contracts/planned")
    _ = (tmp_path / "contracts" / "planned" / "a.scenario").write_text("")
    assert gate.replay_check(tmp_path) == [
        "no spec outside draft, so there is nothing to replay-check"
    ]


COPY = "10 open\n"
"""A copied scenario file's text."""


def _locked_copy(tmp_path: Path, lock: dict[str, str]) -> Path:
    """A repository holding `contracts/inventory/basic.scenario` and the given lock beside it."""
    folder = tmp_path / "contracts" / "inventory"
    folder.mkdir(parents=True)
    _ = (folder / "basic.scenario").write_text(COPY)
    _ = (folder / "basic.lock.json").write_text(json.dumps(lock))
    return tmp_path


def _lock(**changes: str) -> dict[str, str]:
    lock = {
        "source": "OWNER/stock-api",
        "commit": "a" * 40,
        "path": "contracts/inventory/basic.scenario",
        "sha256": hashlib.sha256(COPY.encode()).hexdigest(),
    }
    return {**lock, **changes}


def test_a_copy_that_hashes_to_its_lock_passes(tmp_path: Path) -> None:
    assert tidy.check_copy_locks(_locked_copy(tmp_path, _lock())) == []
    assert tidy.check_copy_locks(tmp_path / "nowhere") == []


@pytest.mark.parametrize(
    ("lock", "problem"),
    [
        pytest.param(_lock(sha256="0" * 64), "never edit the copy", id="edited copy"),
        pytest.param(_lock(commit="main"), "full 40-character commit", id="short commit"),
        pytest.param(
            _lock(path="contracts/inventory/gone.scenario"), "missing; copy", id="no copy"
        ),
        pytest.param({"source": "OWNER/stock-api"}, "needs JSON with string fields", id="fields"),
    ],
)
def test_a_lock_the_copy_does_not_match_fails(
    tmp_path: Path, lock: dict[str, str], problem: str
) -> None:
    problems = tidy.check_copy_locks(_locked_copy(tmp_path, lock))
    assert any(problem in line for line in problems), problems


@pytest.mark.parametrize(
    ("answers", "left_out"),
    [
        ("delivery: prototype\n", tidy.PROTOTYPE_PATHS),
        ("delivery: gated\n", tidy.GATED_PATHS),
        ("formal_model: false\n", tidy.GATED_PATHS),
    ],
)
def test_a_project_docs_may_name_what_its_delivery_left_in_the_template(
    tmp_path: Path, answers: str, left_out: tuple[str, ...]
) -> None:
    _ = (tmp_path / tidy.COPIER_ANSWERS).write_text(answers)
    (tmp_path / ".github").mkdir()
    (tmp_path / "docs").mkdir()
    assert tidy.paths_left_in_the_template(tmp_path) == left_out
    _ = (tmp_path / "docs" / "a.md").write_text(f"`{left_out[0]}/x.yml` and `docs/missing.md`\n")
    assert tidy.check_doc_paths(tmp_path) == [
        "docs/a.md: `docs/missing.md` does not exist; fix or drop the reference"
    ]


def test_the_template_leaves_nothing_out_of_its_own_docs(tmp_path: Path) -> None:
    _ = (tmp_path / tidy.COPIER_ANSWERS).write_text("delivery: prototype\n")
    _ = (tmp_path / tidy.COPIER_SETTINGS).write_text("")
    assert tidy.paths_left_in_the_template(tmp_path) == ()
    assert tidy.paths_left_in_the_template(tmp_path / "none") == ()


def test_only_a_prototype_without_workflows_skips_zizmor(tmp_path: Path) -> None:
    assert gate.check_workflows(tmp_path) != []
    _ = (tmp_path / tidy.COPIER_ANSWERS).write_text("delivery: prototype\n")
    assert gate.check_workflows(tmp_path) == []
