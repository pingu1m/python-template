"""A plan written for a cheap implementer carries what that implementer can't work out alone.

A plan whose `Tier:` line says `cheap` must have an `## Allowed files` section, a
`## Stop conditions` section and at least one `### Step` heading, and every step must hold a
"Done when" line (plans/README.md, research sp-02). Cheap models follow a plan literally and rarely
ask when it is ambiguous, so a missing stop rule or finish line is filled by a guess. Plans for
other tiers are not checked. Every Markdown file in `plans/` but its README is a plan,
`_template-cheap.md` included. `tidy` runs this check.
"""

import re
from pathlib import Path

CHEAP_TIER = re.compile(r"^Tier: *cheap *$", re.MULTILINE)
"""The line that marks a plan for the cheap tier."""

REQUIRED_SECTIONS = (
    ("## Allowed files", "list the files the steps may touch"),
    ("## Stop conditions", "say when the implementer stops and hands back"),
)
"""The sections a cheap-tier plan needs, each with what it must say."""

STEP_HEADING = "### Step"
"""Opens one step of a plan."""

NO_STEPS = (
    f"`Tier: cheap` plan has no `{STEP_HEADING}` headings; write each step with its own Done when"
    " line, or plan for a higher tier"
)
"""The problem for a cheap-tier plan with no steps, with the fix."""

DONE_WHEN = re.compile(r"done when", re.IGNORECASE)
"""The finish line every step of a cheap-tier plan names."""


def check(root: Path) -> list[str]:
    """One problem per gap in each plan under `root/plans`, naming the file."""
    plans = sorted((root / "plans").glob("*.md"))
    return [
        f"{plan.relative_to(root)}: {problem}"
        for plan in plans
        if plan.name != "README.md"
        for problem in cheap_plan_problems(plan.read_text())
    ]


def cheap_plan_problems(text: str) -> list[str]:
    """What a plan lacks for its tier, each phrased with its fix; empty for non-cheap plans."""
    if not CHEAP_TIER.search(text):
        return []
    lines = [line.strip() for line in text.splitlines()]
    problems = [
        f"`Tier: cheap` plan has no `{heading}` section; {fix}, or plan for a higher tier"
        for heading, fix in REQUIRED_SECTIONS
        if heading not in lines
    ]
    found = _steps(lines)
    if not found:
        problems.append(NO_STEPS)
    problems += [
        f"step `{heading}` has no Done when line; add the command and its expected output"
        for heading, body in found
        if not DONE_WHEN.search(body)
    ]
    return problems


def _steps(lines: list[str]) -> list[tuple[str, str]]:
    """Each step's heading and its lines up to the next heading of level 2 or 3."""
    steps: list[tuple[str, str]] = []
    for index, line in enumerate(lines):
        if not line.startswith(STEP_HEADING):
            continue
        body: list[str] = []
        for following in lines[index + 1 :]:
            if following.startswith(("## ", "### ")):
                break
            body.append(following)
        steps.append((line, "\n".join(body)))
    return steps
