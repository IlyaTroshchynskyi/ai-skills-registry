"""Parts of a project that call a language model: how they are found, what is asked about them, what it decides."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import assess.parts
import assess.validation
import assess.verdicts
import pytest
import scan.patterns
from assess_repo_helpers import SKILL, answers, finding, planned, run

MODEL_CODES = {"LLM", "PRM", "EVL", "AGT", "RAG"}
CHAT = "import anthropic\n\n\ndef ask(text):\n    return anthropic.Anthropic().messages.create(messages=[text])\n"


def plan_of(out: Path, **changed: Any) -> dict[str, Any]:
    part = {"id": "app", "prefix": "APP", "paths": ["app/"], **changed}
    plan = {"language": "English", "components": [part]}
    (out / "plan.json").write_text(json.dumps(plan))
    return plan


@pytest.mark.parametrize(
    "line",
    [
        "import anthropic",
        "from openai import OpenAI",
        "} from '@langchain/core/messages';",
        "import { generateText } from 'ai';",
        'client = boto3.client("bedrock-runtime")',
        "import dev.langchain4j.model.chat.ChatModel;",
        "using OpenAI.Chat;",
        '\t"github.com/openai/openai-go"',
        'fetch("https://api.openai.com/v1/chat/completions")',
        "from pgvector.sqlalchemy import Vector",
        "from mcp.server.fastmcp import FastMCP",
    ],
)
def test_a_call_of_a_model_or_its_search_is_noticed(line: str) -> None:
    assert scan.patterns.SIGNALS["language model"].search(line)


@pytest.mark.parametrize(
    "line",
    [
        "# we may use openai later",
        "from app.models import User",
        "import { main } from './ai-page'",
        "class Agent: ...",
    ],
)
def test_ordinary_code_is_not_taken_for_a_model(line: str) -> None:
    assert not scan.patterns.SIGNALS["language model"].search(line)


def test_the_inventory_names_the_files_that_use_a_model(project: Path, tmp_path: Path) -> None:
    (project / "app" / "chat.py").write_text(CHAT)
    (project / "app" / "test_chat.py").write_text(CHAT)
    summary = run("scan_repo", "inventory", project, "--out", tmp_path / "out")[1]
    assert summary["language_model"] == ["app/chat.py"]


def test_the_plan_has_to_say_whether_a_part_uses_a_model(project: Path, tmp_path: Path) -> None:
    (project / "app" / "chat.py").write_text(CHAT)
    out = tmp_path / "out"
    run("scan_repo", "inventory", project, "--out", out)
    plan_of(out)
    with pytest.raises(AssertionError, match="language_model.*app/chat.py"):
        run("assessment", "prepare", "--out", out)
    for said, codes in ((True, MODEL_CODES), (False, set())):
        plan_of(out, language_model=said)
        run("assessment", "prepare", "--out", out)
        task = json.loads((out / "tasks" / "app.json").read_text())
        assert {sign[:3] for sign in task["signs"]} & MODEL_CODES == codes
        assert ("rubric-llm.md" in " ".join(task["read_first"])) is said
    assert (out / "rules" / "rubric-llm.md").is_file()


def test_only_the_part_with_the_model_gets_its_criteria_and_the_dates() -> None:
    plan = {
        "components": [{"id": "a", "language_model": False}, {"id": "b", "language_model": True}],
        "infrastructure": {"id": "infrastructure"},
    }
    codes = {part["id"]: set(assess.parts.criteria_of(part)) for part in assess.parts.parts_of(plan)}
    assert codes["b"] >= MODEL_CODES and not (codes["a"] | codes["infrastructure"]) & MODEL_CODES
    assert assess.parts.rules_for(plan["components"][1])[2:] == ["rubric-code.md", "rubric-llm.md"]
    assert assess.parts.needs_support_dates({"id": "b", "language_model": True, "criteria": ["LLM"]})
    assert not assess.parts.needs_support_dates({"id": "a", "criteria": ["ERR"]})


def verdict_with(**signs: dict[str, Any]) -> dict[str, Any]:
    given = {sign: item for group in signs.values() for sign, item in group.items()}
    levels = {code: assess.verdicts.level(given, code) for code in {sign[:3] for sign in given}}
    return assess.verdicts.component_verdict({"id": "app"}, {"signs": given}, levels, [], [])


def test_without_evaluation_there_is_no_keep() -> None:
    assert verdict_with(evl=answers("EVL"))["verdict"] == "keep"
    for bad in ({"M1": "yes"}, {"A1": "no"}, {"N1": "yes"}):
        verdict = verdict_with(evl=answers("EVL", **bad))
        assert (verdict["verdict"], verdict["because"]) == ("rework", ["EVL"]), bad


def test_a_model_outside_critical_scenarios_changes_no_verdict() -> None:
    signs = {sign: {"answer": "n/a", "note": "only names a chat"} for sign in answers("EVL")}
    assert verdict_with(evl=signs)["verdict"] == "keep"


def test_other_weak_criteria_of_a_model_do_not_decide_alone() -> None:
    assert verdict_with(prm=answers("PRM", N3="yes"))["verdict"] == "keep"


@pytest.mark.parametrize(
    ("evidence", "errors"),
    [
        ([], 1),
        (["searched evals/ and tests/: 0 matches"], 1),
        (["app/"], 1),
        (["app/main.py:900"], 1),
        (["docs/quality.md:3"], 1),
        (["0 matches", "app/main.py:3"], 0),
    ],
)
def test_an_absent_evaluation_cannot_be_called_unknown(evidence: list[str], errors: int, files: Any) -> None:
    signs = answers("EVL", A1="cannot tell")
    signs["EVL-A1"]["evidence"] = evidence
    found = assess.validation.sign_errors(files, {"id": "app", "criteria": ["EVL"]}, {"signs": signs}, set())
    assert len(found) == errors and all(text.startswith("EVL-A1") and "another place" in text for text in found)


@pytest.mark.parametrize(("place", "verdict"), [("0 matches", "insufficient data"), ("app/main.py:3", "keep")])
def test_an_answer_that_nobody_corrected_gives_no_keep(place: str, verdict: str, project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [], answers("ERR"))
    plan_of(out, criteria=["EVL"])
    signs = answers("EVL", A1="cannot tell")
    signs["EVL-A1"]["evidence"] = [place]
    result = {"signs": signs, "findings": [], "files_read": ["app/main.py"]}
    (out / "agents" / "app.json").write_text(json.dumps(result))
    found = run("assessment", "grade", "--out", out)[1]["components"]["app"]["verdict"]
    assert found["verdict"] == verdict and ("EVL-A1" in " ".join(found["because"])) == (verdict != "keep")


def test_absent_evaluation_is_reviewed_and_comes_before_new_features(project: Path, tmp_path: Path) -> None:
    absent = finding(criterion="EVL", signs=["EVL-A1"], kind="tech debt/maintenance", severity="medium")
    out = planned(project, tmp_path, [absent], answers("ERR"))
    plan_of(out, criteria=["EVL"])
    result = {"signs": answers("EVL", A1="no"), "findings": [absent], "files_read": ["app/main.py"]}
    (out / "agents" / "app.json").write_text(json.dumps(result))
    assert run("assessment", "review-task", "--out", out)[1]["claims"] == 1
    (out / "review").mkdir()
    (out / "review" / "review.json").write_text(json.dumps([{"id": "APP-1", "answer": "confirmed", "reason": "r"}]))
    run("assessment", "grade", "--out", out)
    scope = json.loads((out / "assessment.json").read_text())["scope_of_work"]
    assert scope["before_new_features"]["fixes"] == 1 and not scope["can_wait"]["fixes"]


def test_the_rules_name_evaluation_wherever_they_name_what_decides() -> None:
    rules = " ".join((SKILL / "references" / "verdict-rules.md").read_text(encoding="utf-8").split())
    keep = rules.split("### Step 3. Keep")[1].split("### Step 4.")[0]
    rework = rules.split("### Step 4. Rework")[1].split("### What a verdict")[0]
    reviewed = rules.split("### Who checks a finding")[1].split("## What is already")[0]
    assert all("`EVL`" in text for text in (keep, rework, reviewed))


def test_the_readme_says_how_well_each_sign_for_models_is_supported() -> None:
    readme = (SKILL / "README.md").read_text(encoding="utf-8")
    table = readme.split("### Criteria for language models")[1].split("Where these sources disagree")[0]
    named = re.findall(r"`([A-Z]{3}-[SANM]\d)`", table)
    signs = [sign for own in assess.parts.rubric_signs("llm").values() for sign in own]
    assert sorted(named) == sorted(signs)
