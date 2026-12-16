"""Each Copier `.jinja` twin renders, with this repository's answers, to the plain file beside it.

The template repository keeps both: the plain file is what GitHub and the gate read here, the twin
is what Copier writes into a new project (Copier skips a file whose `.jinja` sibling exists).
Editing one without the other fails this test. The template answers `formal_model` yes, so its
plain files carry the Lean model; rendered with no, the twins name no Lean file. `README.md.jinja`
is the exception: it is the new project's own short README, not a copy of this repository's pitch,
so it is checked on its own: it renders, its links resolve, and it names no example-domain file a
project will delete.
"""

import json
import re
from pathlib import Path
from typing import cast

import pytest

from tools import rename_package, tidy

ROOT = Path(__file__).resolve().parents[2]
"""The repository root."""

CODEOWNERS = ".github/CODEOWNERS"
"""The ownership file; its plain copy ends with a block the project's twin leaves out."""

SETTINGS = ".claude/settings.json"
"""The agent permissions; its plain copy also guards `copier.yml`, which no project has."""

TWINS = (
    "AGENTS.md",
    "justfile",
    CODEOWNERS,
    SETTINGS,
    ".github/workflows/ci.yml",
    "specs/ledger.md",
    "docs/deeper-verification.md",
    "docs/adr/0001-functional-core.md",
    "verification/TRUSTED-BASE.md",
)
"""The plain files whose `.jinja` twin renders to them with this repository's answers."""

NO_LEAN_WITHOUT_THE_MODEL = (".github/workflows/ci.yml", "specs/ledger.md")
"""Twins that must not mention Lean at all when a project has no formal model."""

TEMPLATE_ANSWERS: dict[str, str | bool] = {
    "project_name": "python-template",
    "owner": "pingu1m",
    "formal_model": True,
    "delivery": "gated",
}
"""The answers this repository's plain files are written with; `owner` has no default in Copier."""

WITHOUT_THE_MODEL = {**TEMPLATE_ANSWERS, "formal_model": False}
"""A gated project without the Lean model."""

DEFAULT_PROJECT = {**WITHOUT_THE_MODEL, "delivery": "prototype"}
"""The default project: no Lean model, shipped as a prototype (docs/dev-flow.md)."""

TEMPLATE_ONLY = "# Template only:"
"""The comment opening the last block of the plain CODEOWNERS: paths no project has."""

FORMAL_MODEL_PATHS = (
    "verification/lean-model",
    "verification/spec-mutants.sh",
    "verification/check-axioms.sh",
    "verification/README.md",
    "tests/core/test_lean_oracle.py",
)
"""What Copier leaves out of a project that answers `formal_model` no."""

PROJECT_README = "README.md.jinja"
"""The README Copier writes into a new project in place of this repository's `README.md`."""

BLOCK_TAG = re.compile(r"\{% (raw|endraw|if not \w+|if \w+ [!=]= '\w+'|if \w+|else|endif) %\}")
"""The Jinja block tags the twins use; any other tag fails the render."""

VARIABLE = re.compile(r"\{\{ (\w+) \}\}")
"""A plain `{{ name }}` substitution."""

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


def excluded(copier_yml: str) -> tuple[list[str], list[str]]:
    """The `_exclude` entries: those always left out, and those left out without `formal_model`.

    The entries that depend on `delivery` are in neither list (see `excluded_by_delivery`).
    """
    always: list[str] = []
    without_the_model: list[str] = []
    for entry in _exclude_entries(copier_yml):
        if match := re.fullmatch(r"\{% if not formal_model %\}(.+)\{% endif %\}", entry):
            without_the_model.append(match.group(1))
        elif not entry.startswith("{% if delivery "):
            always.append(entry)
    return always, without_the_model


def excluded_by_delivery(copier_yml: str) -> dict[str, list[str]]:
    """The `_exclude` entries left out of a `prototype` project and of a `gated` one."""
    left_out: dict[str, list[str]] = {"prototype": [], "gated": []}
    for entry in _exclude_entries(copier_yml):
        if match := re.fullmatch(
            r"\{% if delivery ([!=]=) 'prototype' %\}(.+)\{% endif %\}", entry
        ):
            left_out["prototype" if match.group(1) == "==" else "gated"].append(match.group(2))
    return left_out


def _exclude_entries(copier_yml: str) -> list[str]:
    entries = copier_yml.split("\n_exclude:\n", 1)[1].split("\n\n", 1)[0]
    return [line.removeprefix("  - ").strip('"') for line in entries.splitlines()]


def render(template: str, answers: dict[str, str | bool]) -> str:
    """Render the Jinja subset the twins use, as Copier does with `trim_blocks` and `lstrip_blocks`.

    Supported: `{{ name }}`, `{% if name %}`, `{% if not name %}`, `{% if name == 'value' %}`,
    `{% if name != 'value' %}`, `{% else %}`, `{% endif %}`,
    and `{% raw %}` ... `{% endraw %}`. A block tag alone on its line leaves no line behind,
    except `{% raw %}`, whose newline Jinja keeps: start the raw text on the tag's own line.
    """
    output: list[str] = []
    conditions: list[bool] = []
    raw = False
    position = 0
    for found in BLOCK_TAG.finditer(template):
        tag = found.group(1)
        if raw and tag != "endraw":
            continue
        text = template[position : found.start()]
        line_start = text.rfind("\n") + 1
        starts_a_line = line_start > 0 or position == 0 or template[position - 1] == "\n"
        if starts_a_line and not text[line_start:].strip(" \t"):
            text = text[:line_start]
        if all(conditions):
            output.append(text if raw else _substitute(text, answers))
        trims_newline = tag != "raw" and template.startswith("\n", found.end())
        position = found.end() + int(trims_newline)
        raw = _next_state(tag, conditions, answers, raw=raw)
    assert not raw, "every raw block is closed"
    assert not conditions, "every if block is closed"
    tail = template[position:]
    output.append(_substitute(tail, answers))
    return "".join(output)


def _next_state(
    tag: str, conditions: list[bool], answers: dict[str, str | bool], *, raw: bool
) -> bool:
    """Apply one block tag to the open conditions; return whether a raw block is now open."""
    if tag in {"raw", "endraw"}:
        return tag == "raw"
    if tag == "else":
        conditions[-1] = not conditions[-1]
    elif tag == "endif":
        _ = conditions.pop()
    elif match := re.fullmatch(r"if (\w+) ([!=]=) '(\w+)'", tag):
        name, operator, value = match.groups()
        conditions.append((answers[name] == value) == (operator == "=="))
    else:
        name = tag.split()[-1]
        conditions.append(bool(answers[name]) != tag.startswith("if not "))
    return raw


def _substitute(text: str, answers: dict[str, str | bool]) -> str:
    rendered = VARIABLE.sub(lambda found: str(answers[found.group(1)]), text)
    assert not re.search(r"\{\{|\{%|\{#", rendered), "only the supported Jinja syntax is used"
    return rendered


def project_copy(plain: str, text: str) -> str:
    """What the twin of `plain` must render to: the plain text, less what only the template has."""
    if plain == CODEOWNERS:
        return text.split(TEMPLATE_ONLY, 1)[0]
    if plain == SETTINGS:
        lines = text.splitlines(keepends=True)
        return "".join(line for line in lines if f"(./{tidy.COPIER_SETTINGS})" not in line)
    return text


def test_the_questions_and_their_defaults() -> None:
    copier_yml = (ROOT / "copier.yml").read_text()
    assert default_answers(copier_yml) == {
        "project_name": "python-template",
        "formal_model": "false",
        "delivery": "prototype",
    }
    owner = copier_yml.split("\nowner:\n", 1)[1]
    assert "  validator: " in owner
    formal_model = copier_yml.split("\nformal_model:\n", 1)[1]
    assert "  type: bool\n" in formal_model
    assert "docs/deeper-verification.md#should-this-be-proved" in formal_model
    delivery = copier_yml.split("\ndelivery:\n", 1)[1]
    assert "  choices: [gated, prototype]\n" in delivery


@pytest.mark.parametrize("plain", TWINS)
def test_the_twin_renders_to_the_plain_file(plain: str) -> None:
    twin = (ROOT / f"{plain}.jinja").read_text()
    assert render(twin, TEMPLATE_ANSWERS) == project_copy(plain, (ROOT / plain).read_text())


@pytest.mark.parametrize("plain", NO_LEAN_WITHOUT_THE_MODEL)
def test_without_the_model_the_twin_never_mentions_lean(plain: str) -> None:
    rendered = render((ROOT / f"{plain}.jinja").read_text(), WITHOUT_THE_MODEL)
    assert re.findall(r"(?i)\blean\b|lean-model|lean_", rendered) == []


def test_without_the_model_no_twin_names_an_excluded_path() -> None:
    for plain in TWINS:
        rendered = render((ROOT / f"{plain}.jinja").read_text(), WITHOUT_THE_MODEL)
        assert [path for path in FORMAL_MODEL_PATHS if path in rendered] == [], plain


@pytest.mark.parametrize("plain", [*TWINS, "README.md"])
def test_copier_does_not_exclude_the_rendered_twin(plain: str) -> None:
    assert f"  - {plain}\n" not in (ROOT / "copier.yml").read_text()


def test_copier_leaves_out_every_formal_model_file_without_the_model() -> None:
    always, without_the_model = excluded((ROOT / "copier.yml").read_text())
    assert "copier.yml" in always
    assert ".github/workflows/generated-project.yml" in always
    assert without_the_model == list(FORMAL_MODEL_PATHS)
    assert all((ROOT / path).exists() for path in without_the_model)
    files = [
        str(path.relative_to(ROOT))
        for path in ROOT.rglob("*")
        if path.is_file() and not {*tidy.SKIPPED_DIRECTORIES, ".lake"} & set(path.parts)
    ]
    lean_files = [path for path in files if re.search(r"(?i)lean|spec-mutants|axiom", path)]
    assert lean_files
    assert [path for path in lean_files if not path.startswith(FORMAL_MODEL_PATHS)] == []


def test_the_project_codeowners_lists_no_excluded_or_template_path() -> None:
    always, without_the_model = excluded((ROOT / "copier.yml").read_text())
    twin = render((ROOT / f"{CODEOWNERS}.jinja").read_text(), TEMPLATE_ANSWERS)
    patterns = [line.split()[0] for line in twin.splitlines() if line and line[0] != "#"]
    assert patterns
    left_out = [path.strip("/") for path in [*always, *without_the_model]]
    assert [p for p in patterns if p.endswith(".jinja") or p.strip("/") in left_out] == []
    plain = (ROOT / CODEOWNERS).read_text()
    template_only = plain.split(TEMPLATE_ONLY, 1)[1]
    assert "/copier.yml " in template_only
    assert "*.jinja " in template_only


def test_the_project_settings_guard_no_template_only_path() -> None:
    always, _ = excluded((ROOT / "copier.yml").read_text())
    twin = render((ROOT / f"{SETTINGS}.jinja").read_text(), TEMPLATE_ANSWERS)
    permissions = cast("dict[str, dict[str, list[str]]]", json.loads(twin))["permissions"]
    rules = [rule for rules in permissions.values() for rule in rules]
    assert "Edit(./specs/**)" in rules
    assert [rule for rule in rules if any(f"(./{path})" in rule for path in always)] == []
    assert f"Edit(./{tidy.COPIER_SETTINGS})" in (ROOT / SETTINGS).read_text()


def test_render_handles_names_conditions_and_raw_blocks() -> None:
    answers: dict[str, str | bool] = {"project_name": "x", "flag": False}
    assert render("# {{ project_name }}\n", answers) == "# x\n"
    assert render("a\n{% if flag %}\nb\n{% else %}\nc\n{% endif %}\nd\n", answers) == "a\nc\nd\n"
    assert render("a{% if not flag %} b{% endif %}.\n", answers) == "a b.\n"
    assert render("{% raw %}${{ x }}\n{% endraw %}\n", answers) == "${{ x }}\n"
    assert render("{% raw %}\na\n{% endraw %}\n", answers) == "\na\n"
    with pytest.raises(AssertionError):
        _ = render("{% for a in b %}", answers)
    with pytest.raises(AssertionError):
        _ = render("{% if flag %}", answers)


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


def domain_noun_lines(name: str) -> list[str]:
    """Lines whose prose calls the example by the package name, outside `specs/` and `contracts/`.

    After a rename that prose would read as if the example were the new product ("the clinic's
    rules"), so the template calls the example by its domain instead (bank accounts). The spec and
    scenarios are owner-owned and leave with the example.
    """
    article = rf"\b(?:the|an?|example|same|this)\s+{name}\b(?![/_-]|\.\w)"
    noun = re.compile(rf"(?i){article}|\b{name}'s\b|\b{name}\s+(?:service|HTTP|reference)\b")
    found: list[str] = []
    for path in sorted(ROOT.rglob("*")):
        shown = path.relative_to(ROOT)
        skipped = {*tidy.SKIPPED_DIRECTORIES, ".lake", "specs", "contracts"} & set(shown.parts)
        if not path.is_file() or skipped or path.name == "uv.lock":
            continue
        lines = path.read_text(errors="ignore").splitlines()
        found += [f"{shown}:{n}" for n, line in enumerate(lines, 1) if noun.search(line)]
    return found


def test_prose_calls_the_example_by_its_domain_not_the_package_name() -> None:
    assert domain_noun_lines(rename_package.CURRENT_NAME) == []


def test_copier_leaves_out_what_the_delivery_answer_does_not_use() -> None:
    left_out = excluded_by_delivery((ROOT / "copier.yml").read_text())
    assert left_out == {
        "prototype": list(tidy.PROTOTYPE_PATHS),
        "gated": list(tidy.GATED_PATHS),
    }
    assert all((ROOT / path).exists() for paths in left_out.values() for path in paths)


@pytest.mark.parametrize("twin", [PROJECT_README, "AGENTS.md.jinja"])
def test_a_prototype_project_is_told_how_it_ships(twin: str) -> None:
    template = (ROOT / twin).read_text()
    prototype = render(template, DEFAULT_PROJECT)
    gated = render(template, WITHOUT_THE_MODEL)
    assert "docs/prototype-flow.md" in prototype
    assert "docs/prototype-flow.md" not in gated
    assert "docs/dev-flow.md" in prototype
    assert [path for path in tidy.PROTOTYPE_PATHS if path in prototype] == []
