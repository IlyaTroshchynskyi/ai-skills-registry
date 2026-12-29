"""What the assess-repo skill says about things that are already done well."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import assess.strengths
import pytest
from assess_repo_helpers import SKILL, answers, finding, graded, planned, run

PLACE = "app/main.py:1"


def verdict_on_errors(
    files: Any, findings: list[dict[str, Any]], *more: dict[str, Any], **changed: str
) -> dict[str, Any]:
    parts = [{"id": "app", "signs": answers("ERR", **changed)}, *more]
    result = assess.strengths.done_well(files, parts, findings)
    return next(item for item in [*result["topics"], *result["not_listed"]] if item["topic"] == "Errors and logs")


def test_topics_are_read_from_the_rules() -> None:
    assert list(assess.strengths.topics()) == [
        "Architecture",
        "Boundaries of modules",
        "Validation of input",
        "Access rights",
        "Tests",
        "Errors and logs",
        "Database",
        "Secrets",
    ]
    rules = " ".join((SKILL / "references" / "verdict-rules.md").read_text(encoding="utf-8").split())
    assert f"**{assess.strengths.GOOD}**" in rules and f"**{assess.strengths.GOOD_EXCEPT}**" in rules
    assert "at most three for a part" in rules and assess.strengths.MOST_STRENGTHS == 3


def test_a_topic_is_good_when_its_main_signs_hold(files: Any) -> None:
    topic = verdict_on_errors(files, [])
    assert (topic["verdict"], topic["except"], topic["places"]) == ("good", [], [PLACE])


@pytest.mark.parametrize(
    ("changed", "verdict", "exceptions"),
    [
        ({"severity": "medium"}, "good, except", ["APP-1"]),
        ({"severity": "low"}, "good", []),
        ({"severity": "medium", "signs": ["ERR-N3"]}, "good", []),
        ({"severity": "medium", "status": "rejected"}, "good", []),
    ],
)
def test_medium_findings_near_the_topic_are_its_exceptions(
    files: Any, changed: dict[str, Any], verdict: str, exceptions: list[str]
) -> None:
    topic = verdict_on_errors(files, [finding(**{"status": "confirmed", **changed})])
    assert (topic["verdict"], topic["except"]) == (verdict, exceptions)


def test_a_weak_topic_is_not_praised(files: Any) -> None:
    serious = finding(status="confirmed", severity="high")
    assert verdict_on_errors(files, [serious])["because"] == ["APP-1"]
    assert verdict_on_errors(files, [], S2="no")["because"] == ["ERR-S2"]
    assert verdict_on_errors(files, [], S2="cannot tell")["because"] == ["ERR-S2"]
    assert verdict_on_errors(files, [], M1="yes")["because"] == ["ERR-M1"]


def test_every_part_has_to_be_good_and_a_part_without_the_topic_does_not_count(files: Any) -> None:
    other = lambda answer: {"id": "names", "signs": answers("ERR", A1=answer)}
    assert verdict_on_errors(files, [], other("no"))["because"] == ["ERR-A1"]
    assert verdict_on_errors(files, [], other("n/a"))["verdict"] == "good"


def test_a_topic_without_an_answer_or_a_place_is_not_listed(files: Any) -> None:
    unproven = {sign: {"answer": item["answer"], "note": "x"} for sign, item in answers("ERR").items()}
    result = assess.strengths.done_well(files, [{"id": "app", "signs": unproven}], [])
    reasons = {item["topic"]: item["because"] for item in result["not_listed"]}
    assert result["topics"] == [] and len(reasons) == 8
    assert reasons["Errors and logs"] == ["no place in the code"]
    assert reasons["Tests"] == ["does not apply, or was not assessed"]


def test_praise_needs_places_that_exist(project: Path, tmp_path: Path) -> None:
    signs = answers("ERR")
    signs["ERR-A1"] = {"answer": "yes", "note": "fine"}
    signs["ERR-S2"] = {"answer": "yes", "evidence": ["app/main.py:90"]}
    signs["ERR-S3"] = {"answer": "yes", "evidence": ["app/"]}
    out = planned(project, tmp_path, [], signs)
    result = json.loads((out / "agents" / "app.json").read_text())
    sound = {"claim": "c", "gives": "g", "evidence": [PLACE]}
    result["strengths"] = [sound, "the code is clean", {**sound, "evidence": ["app/gone.py:1"]}, sound]
    (out / "agents" / "app.json").write_text(json.dumps(result))
    assert run("assessment", "check", "--out", out)[1]["parts"]["app"]["errors"] == [
        "ERR-S2: no such place: app/main.py:90",
        "ERR-A1: 'yes' needs evidence here, a note is not enough",
        "strengths: at most 3, not 4",
        "strengths, item 2: no 'gives'",
        "strengths, item 2: no 'evidence'",
        "strengths, item 3: no such place: app/gone.py:1",
    ]
    run("assessment", "grade", "--out", out)
    assert json.loads((out / "assessment.json").read_text())["components"][0]["strengths"] == [sound, sound]


def test_topics_reach_the_assessment_and_change_no_verdict(project: Path, tmp_path: Path) -> None:
    result = graded(planned(project, tmp_path, [finding(severity="medium")]), "confirmed")
    assert [(item["topic"], item["except"]) for item in result["done_well"]["topics"]] == [
        ("Errors and logs", ["APP-1"])
    ]
    assert result["components"]["app"]["levels"] == {"ERR": "Needs Improvement"}
    assert result["system"]["verdict"] == "keep"


def test_a_rejected_finding_leaves_no_praise_behind(project: Path, tmp_path: Path) -> None:
    signs = answers("ERR")
    signs["ERR-A1"] = {"answer": "no", "note": "the refund hides errors", "evidence": ["app/main.py:7-8"]}
    out = planned(project, tmp_path, [finding(signs=["ERR-A1"])], signs)
    graded(out, "rejected")
    topics = json.loads((out / "assessment.json").read_text())["done_well"]["topics"]
    assert "the refund hides errors" not in json.dumps(topics) and "app/main.py:7-8" not in json.dumps(topics)


def test_a_merged_finding_still_speaks_against_its_topic(files: Any) -> None:
    gone = finding(status="merged", merged_into="ORD-2")
    kept = finding(id="ORD-2", status="confirmed", signs=["CHG-N2"])
    assert verdict_on_errors(files, [gone, kept])["because"] == ["ORD-2"]
    topic = verdict_on_errors(files, [{**gone, "severity": "medium"}, {**kept, "severity": "medium"}])
    assert (topic["verdict"], topic["except"]) == ("good, except", ["ORD-2"])
