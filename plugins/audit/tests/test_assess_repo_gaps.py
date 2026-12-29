"""What is missing or malformed in the answers of the agents never turns into a good verdict."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import assess.answers
import assess.verdicts
import pytest
from assess.constants import BLOCKERS
from assess_repo_helpers import answers, finding, graded, planned, run, two_parts

ANSWERED = {"signs": {"ERR-S1": {"answer": "yes"}}}


def verdict_of(out: Path, part: str = "app") -> dict[str, Any]:
    run("assessment", "grade", "--out", out)
    return saved(out, part)["verdict"]


def saved(out: Path, part: str) -> dict[str, Any]:
    components = json.loads((out / "assessment.json").read_text())["components"]
    return next(item for item in components if item["id"] == part)


def change_json(path: Path, **changed: Any) -> None:
    path.write_text(json.dumps({**json.loads(path.read_text()), **changed}))


def test_a_serious_finding_that_nobody_confirmed_is_a_condition(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [finding()])
    verdict = verdict_of(out)
    condition = "APP-1, which nobody has confirmed, turns out to be wrong"
    assert verdict["verdict"] == "keep" and condition in verdict["conditions"]
    system = json.loads((out / "assessment.json").read_text())["system"]
    assert f"app: {condition}" in system["conditions"]


def test_questions_without_an_answer_are_unknown(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [], answers("ERR"))
    plan = json.loads((out / "plan.json").read_text())
    plan["components"][0]["criteria"] = ["ERR", "TST", "ARC"]
    (out / "plan.json").write_text(json.dumps(plan))
    change_json(out / "agents" / "app.json", signs={**answers("ERR"), "TST-S1": {"answer": "yes", "note": "x"}})
    assert {"TST is confirmed", "ARC is confirmed"} <= set(verdict_of(out)["conditions"])
    assert saved(out, "app")["levels"]["TST"]["result"] == "insufficient data"


def rewrite(case: dict[str, Any], **changed: Any) -> dict[str, Any]:
    result = {**ANSWERED, "rewrite_case": case}
    return assess.verdicts.component_verdict({"id": "app"}, result, {}, [finding(status="confirmed", **changed)], [])


@pytest.mark.parametrize("blockers", [{"blockers": {}}, {}, {"blockers": {"B1": {"note": "x"}}}])
def test_a_blocker_is_open_until_somebody_closes_it(blockers: dict[str, Any]) -> None:
    verdict = rewrite({"cause": "R2", "findings": ["APP-1"], **blockers})
    assert (verdict["verdict"], verdict["open_blockers"]) == ("rework", sorted(BLOCKERS))


def test_a_candidate_for_a_rewrite_is_never_kept() -> None:
    blockers = {name: {"open": name == "B5"} for name in BLOCKERS}
    verdict = rewrite({"cause": "R5", "findings": ["APP-1"], "blockers": blockers}, severity="medium")
    assert (verdict["verdict"], verdict["because"], verdict["open_blockers"]) == ("rework", ["APP-1"], ["B5"])


@pytest.mark.parametrize(
    ("where", "value", "message"),
    [
        ("finding", {"change": {**finding()["change"], "new_files": ["app/errors.py"]}}, "is the number of new files"),
        ("finding", {"evidence": ["app/main.py:7-8"]}, "no such file: app/main.py:7-8"),
        ("finding", {"change": "app/main.py"}, "no field change"),
        ("result", {"signs": {**answers("ERR", N1="yes"), "ERR-S1": "perhaps"}}, "ERR-S1: the answer must be one of"),
        ("result", {"signs": ["ERR-S1"]}, "ERR-S1: no answer"),
        ("result", {"rewrite_case": {"cause": "R2", "findings": "APP-1", "blockers": ["B1"]}}, "say open or closed"),
    ],
)
def test_a_wrong_type_is_named_and_stops_nothing(
    where: str, value: dict[str, Any], message: str, project: Path, tmp_path: Path
) -> None:
    out = planned(project, tmp_path, [finding(**value) if where == "finding" else finding()])
    if where == "result":
        change_json(out / "agents" / "app.json", **value)
    assert message in " ".join(run("assessment", "check", "--out", out)[1]["parts"]["app"]["errors"])
    assert run("assessment", "grade", "--out", out)[0] == 0


def test_answers_of_a_right_type_stay_as_they_are() -> None:
    result = {"signs": answers("ERR"), "findings": [finding()], "gaps": [{"what": "x"}], "noticed": []}
    formed = assess.answers.well_formed(result)
    assert {key: formed[key] for key in result} == result


def test_a_broken_answer_of_the_reviewer_is_reported(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [finding()])
    (out / "review").mkdir()
    (out / "review" / "review.json").write_text("[{'id': ")
    assert run("assessment", "grade", "--out", out)[1]["review_files_unreadable"] == ["review.json"]


def test_a_file_read_in_part_is_not_read(project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out = planned(project, tmp_path, [], answers("ERR"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "home"))
    logs = tmp_path / "home" / "projects" / "p" / "s1" / "subagents"
    logs.mkdir(parents=True)
    reads = [{"file_path": str(out / "tasks" / "app.json")}]
    reads.append({"file_path": str(project / "app" / "main.py"), "offset": 1, "limit": 1})
    blocks = [{"type": "tool_use", "id": str(number), "name": "Read", "input": one} for number, one in enumerate(reads)]
    (logs / "agent-1.jsonl").write_text(json.dumps({"message": {"content": blocks}}))
    code, checked = run("assessment", "check", "--out", out, "--session", "s1")
    assert code == 1 and checked["parts"]["app"]["opened_in_part"] == ["app/main.py"]
    verdict = lambda: run("assessment", "grade", "--out", out, "--session", "s1")[1]["components"]["app"]["verdict"]
    assert verdict()["because"] == ["not read in full: app/main.py"]
    (out / "decisions.json").write_text(json.dumps({"accepted_gaps": {"app": ["app/main.py"]}}))
    assert verdict()["verdict"] == "keep"


@pytest.mark.parametrize(
    ("runs", "app", "names"),
    [
        ([("app", "passed")], True, False),
        ([(".", "passed")], True, True),
        ([(".", "passed"), ("app", "failed")], False, True),
        ([("deploy", "passed")], False, False),
    ],
)
def test_passed_tests_count_only_for_the_code_in_their_folder(
    runs: list[tuple[str, str]], app: bool, names: bool, project: Path, tmp_path: Path
) -> None:
    (project / "names").mkdir()
    (project / "app" / "names.py").rename(project / "names" / "names.py")
    out = tmp_path / "out"
    run("scan_repo", "inventory", project, "--out", out)
    parts = [
        {"id": one, "prefix": one[:3].upper(), "paths": [f"{one}/"], "criteria": ["ERR"]} for one in ("app", "names")
    ]
    (out / "plan.json").write_text(json.dumps({"language": "English", "components": parts}))
    run("assessment", "prepare", "--out", out)
    (out / "agents").mkdir()
    for one, file in (("app", "app/main.py"), ("names", "names/names.py")):
        result = {"signs": answers("ERR"), "findings": [], "files_read": [file]}
        (out / "agents" / f"{one}.json").write_text(json.dumps(result))
    record = [{"repository": "shop", "folder": folder, "command": "x", "result": result} for folder, result in runs]
    (out / "tests.json").write_text(json.dumps(record))
    run("assessment", "grade", "--out", out)
    free = lambda part: "the tests pass" not in " ".join(saved(out, part)["verdict"]["conditions"])
    assert (free("app"), free("names")) == (app, names)


@pytest.mark.parametrize(("target", "verdict"), [("confirmed", "keep"), ("rejected", "rework")])
def test_a_merged_defect_counts_where_it_went(target: str, verdict: str, project: Path, tmp_path: Path) -> None:
    out = two_parts(project, tmp_path, [finding()])
    change = {"files": ["app/names.py:1"], "edit": "lines", "breaks": [], "tests": "no"}
    place = {"file": "app/names.py", "lines": "1", "quote": "NAMES"}
    twin = finding(id="NAM-1", component="names", evidence=[place], change=change)
    signs = json.loads((out / "agents" / "names.json").read_text())["signs"]
    change_json(out / "agents" / "names.json", findings=[twin], signs={**signs, "ERR-N1": {"answer": "yes"}})
    (out / "decisions.json").write_text(json.dumps({"merge": {"NAM-1": "APP-1"}}))
    (out / "review").mkdir()
    reviewed = [{"id": "APP-1", "answer": target}, {"id": "NAM-1", "answer": "confirmed"}]
    (out / "review" / "review.json").write_text(json.dumps(reviewed))
    assert verdict_of(out, "names")["verdict"] == verdict
    result = json.loads((out / "assessment.json").read_text())
    assert list(result["merge_ignored"]) == ([] if target == "confirmed" else ["NAM-1"])
    if target == "confirmed":
        sign = saved(out, "names")["signs"]["ERR-N1"]
        assert (sign["answer"], sign["counts_in"]) == ("n/a", "app")


def test_section_six_may_name_what_was_rejected(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [finding()])
    graded(out, "rejected")
    wrong = lambda: run("assessment", "check-report", "--out", out)[1]["rejected_or_dropped_but_named"]
    (out / "report.md").write_text("## 1. Verdict\n\n## 6. Not verified\n\nAPP-1 was rejected\n\n## 7. Questions\n")
    assert wrong() == []
    (out / "report.md").write_text("## 1. Verdict\n\nAPP-1\n\n## 6. Not verified\n\nAPP-1\n\n## 7. Questions\n")
    assert wrong() == ["APP-1"]
