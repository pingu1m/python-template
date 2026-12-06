"""The plan-tier check: a `Tier: cheap` plan carries what a cheap implementer can't work out."""

from pathlib import Path

from tools import plan_tier, tidy

ROOT = Path(__file__).resolve().parents[2]
"""The repository root."""

SECTIONS = {
    "facts": "## Facts (verified 2026-12-05)\n\n- `parse` takes one `str`\n",
    "allowed": "## Allowed files\n\n- `src/x.py`\n",
    "forbidden": "## Forbidden\n\n- No new dependencies\n",
    "stop": "## Stop conditions\n\n- 2 consecutive red gate runs\n",
    "steps": (
        "## Steps\n\n### Step 1: parse\n\n**Test first** (tests/test_x.py, `test_parse`)\n\n"
        "Done when: `uv run basedpyright` exits 0 and `uv run pytest` prints 1 passed\n\n"
        "### Step 2: render\n\n**Test first** (tests/test_x.py, `test_render`)\n\n"
        "Done when: `uv run python -m tools.gate ci` ends with no failed gate\n"
    ),
}
"""The parts of a complete cheap-tier plan, by name."""


def _cheap_plan(without: tuple[str, ...] = ()) -> str:
    """A cheap-tier plan with every required part, minus the sections named in `without`."""
    parts = [text for name, text in SECTIONS.items() if name not in without]
    return "\n".join(["# Plan", "", "Tier: cheap", "Tier reason: one file", "", *parts])


def test_a_complete_cheap_tier_plan_passes() -> None:
    assert plan_tier.cheap_plan_problems(_cheap_plan()) == []


def test_plans_for_other_tiers_are_not_checked() -> None:
    assert plan_tier.cheap_plan_problems("# Plan\n\nTier: frontier\n") == []
    assert plan_tier.cheap_plan_problems("# Plan\n\nTier: mid\n\n### Step 1: x\n") == []


def test_a_cheap_tier_plan_without_allowed_files_or_stop_conditions_fails() -> None:
    assert plan_tier.cheap_plan_problems(_cheap_plan(("allowed", "stop"))) == [
        (
            "`Tier: cheap` plan has no `## Allowed files` section; list the files the steps may"
            " touch, or plan for a higher tier"
        ),
        (
            "`Tier: cheap` plan has no `## Stop conditions` section; say when the implementer stops"
            " and hands back, or plan for a higher tier"
        ),
    ]


def test_a_cheap_tier_plan_with_no_steps_fails() -> None:
    assert plan_tier.cheap_plan_problems(_cheap_plan(("steps",))) == [
        (
            "`Tier: cheap` plan has no `### Step` headings; write each step with its own Done when"
            " line, or plan for a higher tier"
        )
    ]


def test_a_cheap_tier_plan_without_facts_or_forbidden_fails() -> None:
    assert plan_tier.cheap_plan_problems(_cheap_plan(("facts", "forbidden"))) == [
        (
            "`Tier: cheap` plan has no `## Facts` section; list the call shapes and paths you"
            " checked, or plan for a higher tier"
        ),
        (
            "`Tier: cheap` plan has no `## Forbidden` section; list what no step may do, or plan"
            " for a higher tier"
        ),
    ]


def test_a_step_without_a_done_when_line_fails_and_is_named() -> None:
    plan = _cheap_plan().replace(
        "Done when: `uv run python -m tools.gate ci` ends with no failed gate", "Run the tests."
    )
    assert plan_tier.cheap_plan_problems(plan) == [
        "step `### Step 2: render` has no Done when line; add the command and its expected output"
    ]


def test_a_step_without_a_test_first_line_fails_and_is_named() -> None:
    plan = _cheap_plan().replace("**Test first** (tests/test_x.py, `test_render`)", "")
    assert plan_tier.cheap_plan_problems(plan) == [
        "step `### Step 2: render` has no Test first line; give the test file, name and assertions"
    ]


def test_a_done_when_line_that_only_runs_tests_fails() -> None:
    plan = _cheap_plan().replace("`uv run basedpyright` exits 0 and ", "")
    assert plan_tier.cheap_plan_problems(plan) == [
        (
            "step `### Step 1: parse` has no type check in its Done when line; pytest does not"
            " type-check, so add `uv run basedpyright` (or end with `uv run python -m tools.gate`)"
        )
    ]


def test_every_plan_file_but_the_readme_is_checked_and_problems_name_the_file(
    tmp_path: Path,
) -> None:
    (tmp_path / "plans").mkdir()
    _ = (tmp_path / "plans" / "README.md").write_text("Tier: cheap\n")
    _ = (tmp_path / "plans" / "_template-cheap.md").write_text(_cheap_plan())
    _ = (tmp_path / "plans" / "12-x.md").write_text(_cheap_plan(("stop",)))
    assert plan_tier.check(tmp_path) == [
        (
            "plans/12-x.md: `Tier: cheap` plan has no `## Stop conditions` section; say when the"
            " implementer stops and hands back, or plan for a higher tier"
        )
    ]


def test_tidy_runs_the_plan_tier_check(tmp_path: Path) -> None:
    (tmp_path / "plans").mkdir()
    _ = (tmp_path / "plans" / "12-x.md").write_text(_cheap_plan(("allowed",)))
    assert any(problem.startswith("plans/12-x.md: ") for problem in tidy.check(tmp_path))


def test_every_plan_in_this_repository_and_the_cheap_template_is_complete_for_its_tier() -> None:
    assert "\nTier: cheap\n" in (ROOT / "plans" / "_template-cheap.md").read_text()
    assert plan_tier.check(ROOT) == []
