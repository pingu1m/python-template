"""The evidence bundle passes only on a passing gate record for its commit and passing jobs.

A scratch directory outside git reads its commit as "", so the tests write gate records for "".
"""

import hashlib
import json
from pathlib import Path
from typing import cast

import pytest

from tools import evidence

COMMIT = "0" * 40
"""A stand-in commit id."""

PASSING_GATE: dict[str, object] = {"commit": COMMIT, "result": "passed"}
"""A gate record for `COMMIT` whose gates all passed."""

ALL_JOBS_PASSED = {"gate": "success", "lean": "success", "crosshair": "skipped"}
"""Job results for a pull request, where `crosshair` doesn't run."""

WITH_THE_MODEL = evidence.REQUIRED_JOBS | {evidence.FORMAL_MODEL_JOB}
"""The required jobs of a repository that carries the Lean model."""


def test_a_passing_gate_and_jobs_make_a_passing_bundle() -> None:
    assert evidence.bundle_problems(COMMIT, PASSING_GATE, ALL_JOBS_PASSED, WITH_THE_MODEL) == []


def test_the_lean_job_is_required_only_where_the_model_exists(tmp_path: Path) -> None:
    assert evidence.required_jobs(tmp_path) == {"gate"}
    (tmp_path / evidence.FORMAL_MODEL).mkdir(parents=True)
    assert evidence.required_jobs(tmp_path) == {"gate", "lean"}


def test_without_the_model_the_bundle_needs_no_lean_job() -> None:
    assert evidence.bundle_problems(COMMIT, PASSING_GATE, {"gate": "success"}) == []


def test_an_advisory_job_never_fails_the_bundle() -> None:
    jobs = {**ALL_JOBS_PASSED, "crosshair": "failure"}
    assert evidence.bundle_problems(COMMIT, PASSING_GATE, jobs) == []


@pytest.mark.parametrize(
    ("gate", "jobs", "problem"),
    [
        pytest.param(None, ALL_JOBS_PASSED, "evidence file is missing", id="no gate record"),
        pytest.param(
            {"commit": "1" * 40, "result": "passed"}, ALL_JOBS_PASSED, "another commit", id="commit"
        ),
        pytest.param(
            {"commit": COMMIT, "result": "failed"},
            ALL_JOBS_PASSED,
            "did not pass",
            id="gate failed",
        ),
        pytest.param(
            PASSING_GATE, {**ALL_JOBS_PASSED, "lean": "skipped"}, "`lean` result", id="lean skipped"
        ),
        pytest.param(PASSING_GATE, {"gate": "success"}, "`lean` has no result", id="lean missing"),
        pytest.param(
            PASSING_GATE,
            {**ALL_JOBS_PASSED, "package": "failure"},
            "`package` result",
            id="package failed",
        ),
        pytest.param(
            PASSING_GATE,
            {**ALL_JOBS_PASSED, "gate": "cancelled"},
            "`gate` result",
            id="gate cancelled",
        ),
    ],
)
def test_the_bundle_fails_without_full_evidence(
    gate: dict[str, object] | None, jobs: dict[str, str], problem: str
) -> None:
    problems = evidence.bundle_problems(COMMIT, gate, jobs, WITH_THE_MODEL)
    assert any(problem in line for line in problems), problems


def test_the_bundle_records_the_gate_file_and_every_job(tmp_path: Path) -> None:
    gate_file = tmp_path / "gate.json"
    _ = gate_file.write_text(json.dumps({"change": {"commit": ""}, "result": "passed"}))
    path, problems = evidence.write_bundle(tmp_path, gate_file, ALL_JOBS_PASSED)
    record = cast("dict[str, object]", json.loads(path.read_text()))
    assert problems == []
    assert record["result"] == "passed"
    assert record["jobs"] == [
        {"name": "crosshair", "result": "skipped"},
        {"name": "gate", "result": "success"},
        {"name": "lean", "result": "success"},
    ]
    gate_record = cast("dict[str, object]", record["gate_evidence"])
    assert gate_record["sha256"] == hashlib.sha256(gate_file.read_bytes()).hexdigest()


def test_the_bundle_requires_the_lean_job_where_the_model_exists(tmp_path: Path) -> None:
    (tmp_path / evidence.FORMAL_MODEL).mkdir(parents=True)
    gate_file = tmp_path / "gate.json"
    _ = gate_file.write_text(json.dumps({"change": {"commit": ""}, "result": "passed"}))
    _, problems = evidence.write_bundle(tmp_path, gate_file, {"gate": "success"})
    assert problems == ["required job `lean` has no result"]


def test_a_missing_gate_file_fails_the_bundle(tmp_path: Path) -> None:
    path, problems = evidence.write_bundle(tmp_path, tmp_path / "absent.json", ALL_JOBS_PASSED)
    assert problems == ["the gate's evidence file is missing"]
    assert cast("dict[str, object]", json.loads(path.read_text()))["result"] == "failed"
