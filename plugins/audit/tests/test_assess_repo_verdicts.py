"""Levels, review, verdicts and the check of the report of the assess-repo skill."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import assess.constants
import assess.review
import assess.rework
import assess.verdicts
import pytest
from assess_repo_helpers import answers, finding, graded, planned, run, two_parts


@pytest.mark.parametrize(
    ("changed", "expected"),
    [
        ({}, "Strong"),
        ({"S1": "cannot tell"}, "Adequate"),
        ({"S1": "no"}, "Adequate"),
        ({"A1": "no"}, "Needs Improvement"),
        ({"N1": "yes"}, "Needs Improvement"),
        ({"N1": "cannot tell"}, "Strong"),
        ({"A1": "cannot tell"}, "insufficient data"),
        ({"A1": "cannot tell", "N1": "yes"}, "Needs Improvement"),
        ({"M1": "yes", "N1": "yes"}, "Missing"),
    ],
)
def test_level_follows_the_rules_in_order(changed: dict[str, str], expected: str) -> None:
    assert assess.verdicts.level(answers("TST", **changed), "TST")["result"] == expected


def test_level_is_a_status_when_nothing_applies_or_nothing_was_found() -> None:
    assert (
        assess.verdicts.level({sign: {"answer": "n/a"} for sign in answers("DAT")}, "DAT")["result"] == "not applicable"
    )
    signs = answers("TST", A1="cannot tell", A2="cannot tell")
    for sign in ("TST-A1", "TST-A2"):
        signs[sign]["reason"] = "not found"
    assert assess.verdicts.level(signs, "TST")["result"] == "not found in this repository"


def test_a_recommendation_waits_also_when_its_criterion_is_broken() -> None:
    levels = {"ARC": {"result": "Needs Improvement"}}
    recommendation = finding(severity="low", criterion="ARC", signs=["ARC-S3"])
    assert not assess.rework.before_new_features(recommendation, {}, levels)
    assert assess.rework.before_new_features({**recommendation, "signs": ["ARC-N3"]}, {}, levels)


@pytest.mark.parametrize(
    ("sign", "answer", "statuses", "expected"),
    [
        ("ERR-N1", "yes", ["confirmed"], "yes"),
        ("ERR-N1", "yes", ["rejected"], "no"),
        ("ERR-N1", "yes", ["rejected", "confirmed"], "yes"),
        ("ERR-N1", "yes", ["unproven"], "cannot tell"),
        ("ERR-N1", "yes", [], "cannot tell"),
        ("ERR-A1", "no", ["rejected"], "yes"),
        ("ERR-S1", "no", [], "no"),
        ("ERR-N1", "yes", ["quote checked"], "yes"),
    ],
)
def test_review_changes_the_answer_that_rests_on_the_finding(
    sign: str, answer: str, statuses: list[str], expected: str
) -> None:
    assert assess.review.effective_answer(sign, answer, statuses) == expected


def test_reviewer_sees_only_the_claims_that_decide_and_their_places(project: Path, tmp_path: Path) -> None:
    minor = finding(id="APP-2", severity="medium", claim="not for the reviewer")
    out = planned(project, tmp_path, [finding(), minor])
    _, answer = run("assessment", "review-task", "--out", out)
    assert (answer["claims"], answer["only_quote_checked"]) == (1, 1)
    task = json.loads((out / "tasks" / "review.json").read_text())
    assert task["claims"] == [
        {"id": "APP-1", "claim": "c", "evidence": [{"file": "app/main.py", "lines": "7-8"}]},
    ]


@pytest.mark.parametrize(
    ("changed", "needed"),
    [
        ({"severity": "high"}, True),
        ({"severity": "medium"}, False),
        ({"severity": "medium", "signs": ["ERR-M1"]}, True),
        ({"severity": "medium", "signs": ["ARC-N1"]}, True),
        ({"severity": "medium", "signs": ["TST-A1"]}, True),
        ({"severity": "medium", "signs": ["TST-S1"]}, False),
        ({"severity": "low", "signs": ["PIP-N2"]}, True),
    ],
)
def test_reviewer_gets_what_can_change_a_verdict(changed: dict[str, Any], needed: bool) -> None:
    assert assess.review.needs_review(finding(**changed), {}) is needed


def test_medium_finding_counts_without_a_reviewer(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [finding(severity="medium")])
    _, result = run("assessment", "grade", "--out", out)
    assert result["findings_by_status"] == {"quote checked": 1}
    assert result["components"]["app"]["levels"] == {"ERR": "Needs Improvement"}
    assert result["components"]["app"]["verdict"]["verdict"] == "keep"


def test_confirmed_high_finding_means_rework(project: Path, tmp_path: Path) -> None:
    result = graded(planned(project, tmp_path, [finding()]), "confirmed")
    assert result["components"]["app"]["verdict"]["verdict"] == result["system"]["verdict"] == "rework"


def test_rejected_finding_leaves_the_report_and_the_level(project: Path, tmp_path: Path) -> None:
    result = graded(planned(project, tmp_path, [finding()]), "rejected")["components"]["app"]
    assert result["levels"] == {"ERR": "Strong"} and result["verdict"]["verdict"] == "keep"
    assert (
        result["verdict"]["conditions"][0] == "the build and the tests pass"
        and result["verdict"]["confidence"] == "medium"
    )


def test_unread_file_blocks_keep(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [], answers("ERR"))
    result = json.loads((out / "agents" / "app.json").read_text())
    (out / "agents" / "app.json").write_text(json.dumps({**result, "files_read": []}))
    verdict = run("assessment", "grade", "--out", out)[1]["components"]["app"]["verdict"]
    assert verdict["verdict"] == "insufficient data" and verdict["because"] == ["not read in full: app/main.py"]


def case(cause: str, opened: tuple[str, ...] = (), **more: Any) -> dict[str, Any]:
    blockers = {name: {"open": name in opened} for name in assess.constants.BLOCKERS}
    return {"signs": {"x": 1}, "rewrite_case": {"cause": cause, "findings": ["APP-1"], "blockers": blockers, **more}}


@pytest.mark.parametrize(
    ("result", "verdict", "candidate"),
    [
        (case("R2"), "rewrite", None),
        (case("R2", ("B5",)), "rework", True),
        (case("R1"), "rework", True),
        (case("R1", requirement="two customers"), "rewrite", None),
        (case("R3", ("B1",)), "insufficient data", True),
    ],
)
def test_rewrite_needs_a_cause_and_no_open_blocker(
    result: dict[str, Any], verdict: str, candidate: bool | None
) -> None:
    found = [finding(status="confirmed")]
    record = assess.verdicts.component_verdict({"id": "app"}, result, {}, found, [])
    assert (record["verdict"], record.get("rewrite_candidate")) == (verdict, candidate)


def test_a_defect_of_another_part_is_handed_over_to_its_owner(project: Path, tmp_path: Path) -> None:
    out = two_parts(project, tmp_path, [finding()])
    _, report = run("assessment", "check", "--out", out)
    assert report["parts"]["names"]["errors"] == []
    assert [[one["id"] for one in row["closest"]] for row in report["handed_over"]] == [["APP-1"]]
    result = graded(out, "confirmed")["components"]
    assert (result["app"]["verdict"]["verdict"], result["names"]["verdict"]["verdict"]) == ("rework", "keep")
    assert (result["app"]["levels"]["ERR"], result["names"]["levels"]["ERR"]) == ("Needs Improvement", "Strong")
    saved = json.loads((out / "assessment.json").read_text())["components"]
    assert next(part for part in saved if part["id"] == "names")["levels"]["ERR"]["elsewhere"] == ["APP-1"]


def test_an_answer_leads_to_the_closest_finding_of_the_owner() -> None:
    places = {"APP-1": "1-90", "APP-2": "40-44", "APP-3": "80"}
    findings = [finding(id=name, evidence=[{"file": "a.py", "lines": lines}]) for name, lines in places.items()]
    near = lambda sign, *evidence: [
        one["id"] for one in assess.review.covering(sign, {"evidence": list(evidence)}, findings)
    ]
    assert near("CFG-S1", "a.py:41-43") == ["APP-2"] and near("CFG-S1", "b.py:41") == []
    assert near("CFG-S1", "b.py:1", "a.py:80") == ["APP-3"]
    findings[0]["signs"] = ["CFG-S1"]
    assert near("CFG-S1", "a.py:41-43") == ["APP-1"]


def test_a_handed_over_defect_that_the_owner_did_not_find_is_listed(project: Path, tmp_path: Path) -> None:
    out = two_parts(project, tmp_path, [])
    _, report = run("assessment", "check", "--out", out)
    assert [(row["from"], row["to"], row["signs"], row["closest"]) for row in report["handed_over"]] == [
        ("names", "app", ["ERR-N1"], [])
    ]
    graded(out, "confirmed")
    names = json.loads((out / "assessment.json").read_text())["components"][1]
    assert names["id"] == "names" and names["levels"]["ERR"]["open"] == ["ERR-N1"]


def shared_defect(project: Path, tmp_path: Path, shared: bool) -> dict[str, Any]:
    out = two_parts(project, tmp_path, [finding()])
    result = json.loads((out / "agents" / "names.json").read_text())
    result["signs"]["ERR-N1"]["shared"] = shared
    (out / "agents" / "names.json").write_text(json.dumps(result))
    return graded(out, "confirmed")["components"]["names"]["levels"]


def test_a_shared_defect_lowers_both_parts(project: Path, tmp_path: Path) -> None:
    assert shared_defect(project, tmp_path, shared=True) == {"ERR": "Needs Improvement"}


def test_bugs_are_a_separate_list_that_changes_no_verdict(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [], answers("ERR"))
    result = json.loads((out / "agents" / "app.json").read_text())
    result["noticed"] = [{"what": "w", "place": "app/main.py:7"}]
    (out / "agents" / "app.json").write_text(json.dumps(result))
    plan = json.loads((out / "plan.json").read_text())
    (out / "plan.json").write_text(json.dumps({**plan, "bugs": True}))
    assert run("assessment", "bug-task", "--out", out)[1]["noticed"] == 1
    bug = {key: value for key, value in finding(id="BUG-1").items() if key not in {"criterion", "signs", "kind"}}
    (out / "agents" / "bugs.json").write_text(json.dumps({"findings": [bug], "files_read": []}))
    code, report = run("assessment", "check", "--out", out)
    assert code == 0 and report["parts"]["bugs"]["errors"] == []
    assert run("assessment", "review-task", "--out", out)[1]["claims"] == 1
    (out / "review").mkdir()
    (out / "review" / "review.json").write_text(json.dumps([{"id": "BUG-1", "answer": "confirmed"}]))
    _, result = run("assessment", "grade", "--out", out)
    assert (result["system"]["verdict"], result["bugs"], result["findings_by_status"]) == ("keep", {"confirmed": 1}, {})


def test_without_the_request_there_is_no_search_for_bugs(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [], answers("ERR"))
    assert run("assessment", "grade", "--out", out)[1]["bugs"] == "not searched for"
    with pytest.raises(SystemExit, match="does not ask for bugs"):
        assess.review.bug_task(out)


def test_report_must_name_every_confirmed_finding_and_only_real_places(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [finding()])
    graded(out, "confirmed")
    drawn = json.loads((out / "assessment.json").read_text())["scope_of_work"]["code_to_change"]["without_tests"]
    rows = "".join(f"{row['lines']} lines {row['percent']}% {row['files']} files\n" for row in drawn["rows"].values())
    summary = f"1 fix\n\n{drawn['lines']} lines\n{rows}"
    (out / "report.md").write_text(f"{summary}\n## 1. Verdict\n\n`APP-2` in `app/main.py:90`")
    code, report = run("assessment", "check-report", "--out", out)
    assert code == 1
    assert (report["found_but_absent"], report["unknown_ids"]) == (["APP-1"], ["APP-2"])
    assert report["broken_places"] == ["app/main.py:90: beyond the end of the file"]
    assert report["codes_not_explained_at_the_start"] == ["APP"]
    assert not any(report[f"{what}_absent_from_the_summary"] for what in ("numbers", "percents"))
    (out / "report.md").write_text(f"Scope: 5 fixes, see `app/main.py:1`\n\n## 1. Verdict\n\n{summary}")
    report = run("assessment", "check-report", "--out", out)[1]
    assert report["numbers_absent_from_the_summary"] == [1, 2, 7, 9]
    assert report["percents_absent_from_the_summary"]


@pytest.mark.parametrize(
    ("report", "missing"),
    [
        ("| Code | Part |\n|---|---|\n| `APP` | Shop |\n\n`APP-1` is problem 1\n", []),
        ("APP-1 is bad\n\n| Code | Part |\n|---|---|\n| `APP` | Shop |\n", ["APP"]),
        ("No problem is named\n", []),
    ],
)
def test_the_letters_of_an_id_are_explained_before_the_first_one(
    report: str, missing: list[str], project: Path, tmp_path: Path
) -> None:
    out = planned(project, tmp_path, [finding()])
    graded(out, "confirmed")
    (out / "report.md").write_text(report)
    assert run("assessment", "check-report", "--out", out)[1]["codes_not_explained_at_the_start"] == missing
