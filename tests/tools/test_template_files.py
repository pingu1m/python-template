"""Each Copier `.jinja` twin renders, with this repository's answers, to the plain file beside it.

The template repository keeps both: the plain file is what GitHub and the gate read here, the twin
is what Copier writes into a new project (Copier skips a file whose `.jinja` sibling exists).
Editing one without the other fails this test. `README.md.jinja` is the exception: it is the new
project's own short README, not a copy of this repository's pitch, so it is checked on its own:
it renders, its links resolve, and it names no example-domain file a project will delete.
"""

import re
from pathlib import Path

import pytest

from tools import rename_package, tidy

ROOT = Path(__file__).resolve().parents[2]
"""The repository root."""

TWINS = (".github/CODEOWNERS",)
"""The plain files whose `.jinja` twin renders to them with this repository's answers."""

TEMPLATE_ANSWERS = {"project_name": "python-template", "owner": "pingu1m"}
"""The answers this repository's plain files are written with; `owner` has no default in Copier."""

PROJECT_README = "README.md.jinja"
"""The README Copier writes into a new project in place of this repository's `README.md`."""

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


def test_the_owner_has_no_default_and_is_validated() -> None:
    copier_yml = (ROOT / "copier.yml").read_text()
    assert default_answers(copier_yml) == {"project_name": "python-template"}
    owner = copier_yml.split("\nowner:\n", 1)[1]
    assert "  validator: " in owner


@pytest.mark.parametrize("plain", TWINS)
def test_the_twin_renders_to_the_plain_file(plain: str) -> None:
    twin = (ROOT / f"{plain}.jinja").read_text()
    assert render(twin, TEMPLATE_ANSWERS) == (ROOT / plain).read_text()


@pytest.mark.parametrize("plain", [*TWINS, "README.md"])
def test_copier_does_not_exclude_the_rendered_twin(plain: str) -> None:
    assert f"  - {plain}\n" not in (ROOT / "copier.yml").read_text()


def test_render_substitutes_only_names() -> None:
    assert render("# {{ project_name }}\n", {"project_name": "x"}) == "# x\n"
    with pytest.raises(AssertionError):
        _ = render("{% if a %}", {})


def test_the_project_readme_renders_with_working_links() -> None:
    readme = render((ROOT / PROJECT_README).read_text(), TEMPLATE_ANSWERS)
    links = [found.group(1) for found in re.finditer(r"\]\(([^)#:]+)(?:#[^)]*)?\)", readme)]
    assert links
    assert [link for link in links if not (ROOT / link).exists()] == []


def test_the_project_readme_names_no_example_file() -> None:
    readme = (ROOT / PROJECT_README).read_text()
    paths = tidy.doc_paths(readme)
    assert [path for path in paths if rename_package.CURRENT_NAME in path.lower()] == []
    repository_paths = [path for path in paths if (ROOT / path.split("/")[0]).is_dir()]
    assert repository_paths
    assert [path for path in repository_paths if not (ROOT / path).exists()] == []
