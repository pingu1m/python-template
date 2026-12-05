"""Each Copier `.jinja` twin renders, with the default answers, to the plain file beside it.

The template repository keeps both: the plain file is what GitHub and the gate read here, the twin
is what Copier writes into a new project (Copier skips a file whose `.jinja` sibling exists).
Editing one without the other fails this test.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
"""The repository root."""

TWINS = ("README.md", ".github/CODEOWNERS")
"""The plain files that have a `.jinja` twin."""

pytestmark = pytest.mark.skipif(
    not (ROOT / "copier.yml").exists(), reason="a project made from the template has no twins"
)


def default_answers(copier_yml: str) -> dict[str, str]:
    """Each question's default from `copier.yml`: `name:` lines followed by a `default:` line."""
    answers: dict[str, str] = {}
    question = None
    for line in copier_yml.splitlines():
        if match := re.fullmatch(r"([a-z_]+):", line):
            question = match.group(1)
        elif (match := re.fullmatch(r"  default: (.+)", line)) and question:
            answers[question] = match.group(1)
    return answers


def render(template: str, answers: dict[str, str]) -> str:
    """Replace each `{{ name }}` with its answer; fail on any other Jinja syntax."""
    rendered = re.sub(r"\{\{ (\w+) \}\}", lambda found: answers[found.group(1)], template)
    assert not re.search(r"\{\{|\{%|\{#", rendered), "only `{{ name }}` substitutions are used"
    return rendered


def test_the_questions_have_defaults() -> None:
    answers = default_answers((ROOT / "copier.yml").read_text())
    assert answers == {"project_name": "python-template", "owner": "pingu1m"}


@pytest.mark.parametrize("plain", TWINS)
def test_the_twin_renders_to_the_plain_file(plain: str) -> None:
    answers = default_answers((ROOT / "copier.yml").read_text())
    twin = (ROOT / f"{plain}.jinja").read_text()
    assert render(twin, answers) == (ROOT / plain).read_text()


@pytest.mark.parametrize("plain", TWINS)
def test_copier_does_not_exclude_the_rendered_twin(plain: str) -> None:
    assert f"  - {plain}\n" not in (ROOT / "copier.yml").read_text()


def test_render_substitutes_only_names() -> None:
    assert render("# {{ project_name }}\n", {"project_name": "x"}) == "# x\n"
    with pytest.raises(AssertionError):
        _ = render("{% if a %}", {})
