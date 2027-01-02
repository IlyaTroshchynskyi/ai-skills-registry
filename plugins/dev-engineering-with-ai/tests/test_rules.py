"""The rules as files: where they lie, when they load and what they must keep saying."""
import re
from pathlib import Path

import pytest
from helpers import ROOT

RULES = ROOT / "rules"
LANGUAGE_GROUPS = {"python": "**/*.py", "js": "**/*.{js,jsx,ts,tsx}"}


def list_rules() -> list[Path]:
    return sorted(RULES.rglob("*.md"))


def read_flat(name: str) -> str:
    return " ".join((RULES / name).read_text(encoding="utf-8").split())


def test_rules_lie_in_groups_under_names_of_their_own() -> None:
    groups = {path.relative_to(RULES).parts[0] for path in list_rules()}
    names = [path.name for path in list_rules()]

    assert groups == {"common", *LANGUAGE_GROUPS}
    assert all(len(path.relative_to(RULES).parts) == 2 for path in list_rules())
    assert len(names) == len(set(names))


@pytest.mark.parametrize(("group", "pattern"), LANGUAGE_GROUPS.items())
def test_language_rules_load_only_for_their_files_and_add_to_a_common_rule(group: str, pattern: str) -> None:
    for path in (RULES / group).glob("*.md"):
        assert f'paths:\n  - "{pattern}"\n---\n' in path.read_text(encoding="utf-8"), path
        assert (RULES / "common" / f"{path.stem.removesuffix(f'-{group}')}.md").is_file(), path


def test_readme_says_what_every_rule_sets_and_when_it_loads() -> None:
    table = (ROOT / "README.md").read_text(encoding="utf-8").split("## Rules")[1].split("\n## ")[0]

    assert not [path.stem for path in list_rules() if f"| `{path.stem}` | {path.parent.name} |" not in table]


def test_rules_name_nothing_of_the_project_they_came_from() -> None:
    borrowed = re.compile(r"knex|jsonb|audit|AnswerFill|questionnaire|backend/|frontend/|CLAUDE\.md", re.IGNORECASE)

    leaks = [f"{path.name}:{number}" for path in list_rules()
             for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if borrowed.search(line)]

    assert not leaks, leaks


def test_blank_lines_rule_holds_without_braces() -> None:
    text = read_flat("common/blank-lines.md")

    assert "These rules hold in any language." in text and "none at the start or the end of a block" in text
    assert "Never reformat the ones you do not touch." in text


@pytest.mark.parametrize(("name", "folder"), [("services", "services"), ("repositories", "repositories")])
def test_backend_rules_load_for_both_layouts_and_yield_to_the_project(name: str, folder: str) -> None:
    text = read_flat(f"common/{name}.md")

    assert f'"**/*{name.removesuffix("ies").removesuffix("s")}' in text and f'"**/{folder}/**/*.{{js,ts,py}}"' in text
    assert "An established layout of the project wins over this one" in text
    assert "only when the task asks for it or the change already touches" in text


def test_comments_rule_covers_python_and_javascript() -> None:
    text = read_flat("common/comments.md")

    assert text.startswith("# No comments in code")
    assert all(marker in text for marker in ("`// ...`", "`# ...`", "JSDoc", "TSDoc", "docstrings"))


def test_comments_rule_keeps_text_that_tools_read() -> None:
    text = read_flat("common/comments.md")

    assert all(marker in text for marker in ("shebang", "`# noqa`", "`# type: ignore`", "`// @ts-expect-error`"))


def test_comments_rule_leaves_out_the_part_about_existing_comments() -> None:
    assert "already in the repository" not in read_flat("common/comments.md")


def test_naming_rule_adds_lookalikes_owner_context_and_pure_answers() -> None:
    text = read_flat("common/naming.md")

    assert "Names do not look alike" in text
    assert "let its owner give the context: `address.state`" in text
    assert "`is_paid` and `check_order_limit` do not write" in text


def test_pure_answer_rule_leaves_get_or_create_valid() -> None:
    text = read_flat("common/naming.md")

    assert "`get_or_create_session`" in text and "If it does both" not in text
