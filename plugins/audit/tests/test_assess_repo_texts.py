"""The texts of the assess-repo skill against each other and against its scripts."""

from __future__ import annotations

import json
import re
from pathlib import Path

import assess.charts
import assess.constants
import assess.parts
import pytest
import scan.results
import scan.tools
from assess_repo_helpers import AGENTS, ROOT, SKILL

RUBRICS = [path.name for path in assess.constants.RUBRICS.values()]


@pytest.mark.parametrize(("rubric", "count"), [("rubric-code.md", 12), ("rubric-infra.md", 12), ("rubric-llm.md", 5)])
def test_every_criterion_has_all_levels_and_parts(rubric: str, count: int) -> None:
    text = (SKILL / "references" / rubric).read_text(encoding="utf-8")
    sections = [part for part in re.split(r"^## ", text, flags=re.MULTILINE) if re.match(r"[A-Z]{3}: ", part)]
    assert len(sections) == count
    for section in sections:
        flat = " ".join(section.split())
        assert {letter for _, letter, _ in assess.constants.SIGN_ROW.findall(section)} == set("SANM"), section[:3]
        assert all(
            part in flat
            for part in ("**Why.**", "**Look at.**", "**Check by.**", "**Not a defect.**", "**Insufficient")
        ), section[:3]


def test_signs_named_in_any_text_exist() -> None:
    known = {
        sign
        for kind in assess.constants.RUBRICS
        for signs in assess.parts.rubric_signs(kind).values()
        for sign in signs
    }
    named = {
        sign
        for path in [*SKILL.rglob("*.md"), *(ROOT / "agents").glob("*.md")]
        for sign in re.findall(r"\b[A-Z]{3}-[SANM]\d\b", path.read_text(encoding="utf-8"))
    }
    in_script = assess.constants.SECRET_SIGNS | assess.constants.TOP_SIGNS
    codes = {code for kind in assess.constants.RUBRICS for code in assess.parts.rubric_signs(kind)}
    assert {*assess.constants.SETUP, *assess.constants.DECIDING} <= codes
    assert named | in_script <= known


def test_verdict_rules_and_script_name_the_same_causes_and_blockers() -> None:
    text = (SKILL / "references" / "verdict-rules.md").read_text(encoding="utf-8")
    assert set(re.findall(r"^\| (R\d) \|", text, re.MULTILINE)) == assess.constants.CAUSES
    assert set(re.findall(r"^\| (B\d) \|", text, re.MULTILINE)) == assess.constants.BLOCKERS | {"B7"}


def test_rules_and_script_name_the_same_words() -> None:
    text = " ".join((SKILL / "references" / "verdict-rules.md").read_text(encoding="utf-8").split())
    for word in (
        *assess.constants.SIZES,
        assess.constants.QUOTED,
        *assess.constants.KINDS,
        *assess.constants.EDITS,
        *assess.constants.BREAKS,
    ):
        assert f"`{word}`" in text or f"**{word}**" in text, word


def test_letters_of_the_signs_are_explained_as_the_script_uses_them() -> None:
    readme = (SKILL / "README.md").read_text(encoding="utf-8")
    template = " ".join((SKILL / "report-template.md").read_text(encoding="utf-8").split())
    for letter, name in assess.constants.LEVELS.items():
        assert f"| `{letter}` | {name} |" in readme and f"{letter} {name}" in template


def test_agents_read_no_sources_and_the_readme_has_them_for_every_criterion() -> None:
    for name in (*RUBRICS, "verdict-rules.md", "assessor-guide.md", "bug-guide.md"):
        assert "](http" not in (SKILL / "references" / name).read_text(encoding="utf-8"), name
    readme = (SKILL / "README.md").read_text(encoding="utf-8")
    table = readme.split("### How well each criterion is supported")[1].split("###")[0]
    codes = {code for kind in assess.constants.RUBRICS for code in assess.parts.rubric_signs(kind)}
    assert set(re.findall(r"^\| `([A-Z]{3})` \|", table, re.MULTILINE)) == codes


def test_agents_only_read_and_take_the_rubric_from_its_file() -> None:
    signs = re.compile(r"\| `[A-Z]{3}-[SANM]\d` \|")
    for name in AGENTS:
        front, body = (ROOT / "agents" / f"{name}.md").read_text(encoding="utf-8").split("---\n", 2)[1:]
        assert "tools: Read, Grep, Glob, Write\n" in front and f"name: {name}\n" in front
        assert not signs.search(body)
    assert "rubric-code.md" in (ROOT / "agents" / "code-assessor.md").read_text(encoding="utf-8")
    assert "rubric-infra.md" in (ROOT / "agents" / "infra-assessor.md").read_text(encoding="utf-8")


def test_skill_is_started_by_a_person_and_its_paths_exist() -> None:
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert "disable-model-invocation: true" in text
    for name in re.findall(r"\$\{CLAUDE_SKILL_DIR\}/([\w./-]+)", text):
        assert (SKILL / name).is_file(), name
    copied = {Path(name).name for name in scan.results.RULES}
    assert set(re.findall(r"`(?:<out>/rules/)?([\w-]+\.md)`", text)) - {"CLAUDE.md", "AGENTS.md"} <= copied | {
        "report.md"
    }
    for name in AGENTS:
        assert f"audit:{name}" in text


def test_running_tests_is_not_allowed_in_advance() -> None:
    front = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("---\n", 2)[1]
    assert "run_tests" not in front and "scripts/*" not in front
    readme = " ".join((ROOT / "README.md").read_text(encoding="utf-8").split())
    assert "scripts/*)" not in readme


def test_every_tool_of_the_script_is_described() -> None:
    text = (SKILL / "references" / "tools.md").read_text(encoding="utf-8")
    assert not {tool.binary for tool in scan.tools.TOOLS} - set(re.findall(r"^\| \[([\w-]+)\]", text, re.MULTILINE))


def test_no_text_or_tool_uses_the_history(project: Path) -> None:
    assert "history" not in {word for tool in scan.tools.TOOLS for word in (tool.name + " " + tool.finds).split()}
    for name in (*RUBRICS, "assessor-guide.md"):
        assert "git history" not in " ".join((SKILL / "references" / name).read_text(encoding="utf-8").split())


def test_the_texts_name_the_charts_the_words_and_the_marks_of_the_script() -> None:
    template = (SKILL / "report-template.md").read_text(encoding="utf-8")
    for name in ("code", "problems"):
        assert f"]({assess.charts.FOLDER}/{name}.svg)" in template
    legend = next(line for line in template.splitlines() if line.startswith("🟢"))
    levels = {level: mark for level, mark in assess.charts.GRADE_MARKS.items() if mark != "⚪"}
    assert all(f"(`{level}`)" in legend.split(mark)[1].split("·")[0] for level, mark in levels.items())
    step = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("### 9. Report")[1]
    assert json.loads(step.split("```json")[1].split("```")[0]) == assess.charts.WORDS


def test_the_person_hears_about_the_open_network_and_the_results_are_explained() -> None:
    skill = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
    asked = skill.split("**Whether to build it and run its tests.**")[1].split("3. **Whether to check")[0]
    assert "With a container the network is open" in asked and "say so" in asked
    assert "With a container the network is open" in (ROOT / "README.md").read_text(encoding="utf-8")
    script = (SKILL / "scripts" / "run_tests.py").read_text(encoding="utf-8")
    for name in ("settings_left_out", "new_files_left_out", "ready_not_checked", "containers_not_removed"):
        assert f'"{name}"' in script and f"`{name}`" in skill, name
    assert '"--instead-of"' in script and "`--instead-of " in skill
