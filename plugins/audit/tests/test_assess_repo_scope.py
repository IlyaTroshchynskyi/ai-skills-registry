"""The size of a fix, the scope of work and the diagram of the assess-repo skill."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import assess.diagram
import assess.parts
import assess.report
import assess.rework
import assess.validation
import pytest
from assess_repo_helpers import answers, finding, graded, planned, run


@pytest.mark.parametrize(
    ("change", "size", "count"),
    [
        ({"files": ["app/main.py:7-8"], "edit": "lines"}, "spot", 1),
        ({"files": ["app/main.py:1", "app/main.py:7-8"], "edit": "lines"}, "spot", 1),
        ({"files": ["app/main.py:7", "app/names.py:1"], "edit": "lines"}, "several places", 2),
        ({"files": ["app/main.py"], "edit": "structure"}, "several places", 1),
        ({"files": ["app/main.py"], "new_files": 2, "edit": "structure"}, "refactoring", 3),
        ({"files": ["app/main.py:7"], "edit": "lines", "breaks": ["contract"]}, "refactoring", 1),
        ({"files": ["app/"], "edit": "lines"}, "several places", 2),
    ],
)
def test_size_of_a_change_follows_from_facts(files: Any, change: dict[str, Any], size: str, count: int) -> None:
    one = finding(change={"breaks": [], "tests": "no", **change})
    assert assess.validation.change_errors(files, one["change"]) == []
    result = assess.rework.size_of(files, one)
    assert (result["size"], result["files"], result["at_most"]) == (size, count, change["files"] == ["app/"])


def test_verdict_goes_with_the_amount_of_rework(project: Path, tmp_path: Path) -> None:
    result = graded(planned(project, tmp_path, [finding(), finding(id="APP-2", severity="low")]), "confirmed")
    rework = result["components"]["app"]["rework"]
    assert rework["before_new_features"] == {"fixes": 1, "sizes": {"spot": 1}, "files": 1, "without_tests": 1}
    assert rework["all_findings"]["sizes"] == {"spot": 2} and rework["all_findings"]["files"] == 1


def scope(project: Path, tmp_path: Path, findings: list[dict[str, Any]], **signs: str) -> dict[str, Any]:
    out = planned(project, tmp_path, findings, answers("ERR", **signs))
    (out / "review").mkdir()
    reviewed = [{"id": one["id"], "answer": "confirmed"} for one in findings if one["severity"] == "high"]
    (out / "review" / "review.json").write_text(json.dumps(reviewed))
    return run("assessment", "grade", "--out", out)[1]["scope_of_work"]


def test_scope_of_work_separates_what_comes_first_from_what_can_wait(project: Path, tmp_path: Path) -> None:
    large = {
        "files": ["app/main.py", "app/names.py"],
        "new_files": 1,
        "edit": "structure",
        "breaks": [],
        "tests": "yes",
    }
    findings = [finding(change=large), finding(id="APP-2", severity="medium")]
    result = scope(project, tmp_path, findings, N1="yes")
    assert result["extent"] == "refactoring" and result["source_files"] == 2
    assert result["before_new_features"] == {"fixes": 1, "sizes": {"refactoring": 1}, "files": 3, "without_tests": 0}
    assert result["can_wait"] == {"fixes": 1, "sizes": {"spot": 1}, "files": 1, "without_tests": 1}
    assert [(one["id"], one["files"]) for one in result["largest"]] == [("APP-1", 3)]


def test_scope_of_work_counts_what_a_missing_criterion_needs(project: Path, tmp_path: Path) -> None:
    findings = [finding(), finding(id="APP-2", severity="medium", signs=["ERR-N2"])]
    first = lambda level: assess.rework.before_new_features(
        findings[1], {"because": ["APP-1"]}, {"ERR": {"result": level}}
    )
    assert first("Missing") and not first("Needs Improvement"), "ERR alone rules out keep only at Missing"
    tests = finding(id="APP-3", severity="medium", criterion="TST", signs=["TST-A1"])
    assert assess.rework.before_new_features(tests, {}, {"TST": {"result": "Needs Improvement"}})


def test_scope_of_work_names_what_it_does_not_count(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [finding()])
    result = run("assessment", "grade", "--out", out)[1]["scope_of_work"]
    assert result["extent"] == "nothing" and result["not_counted"] == {"not reviewed": 1}
    assert result["before_new_features"]["fixes"] == 0


def test_a_merged_finding_is_counted_once(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [finding(), finding(id="APP-2")])
    (out / "decisions.json").write_text(json.dumps({"merge": {"APP-2": "APP-1"}}))
    (out / "review").mkdir()
    both = [{"id": name, "answer": "confirmed"} for name in ("APP-1", "APP-2")]
    (out / "review" / "review.json").write_text(json.dumps(both))
    result = run("assessment", "grade", "--out", out)[1]
    assert result["scope_of_work"]["before_new_features"]["fixes"] == 1
    assert result["components"]["app"]["rework"]["before_new_features"]["fixes"] == 1


def test_fixes_in_a_part_that_is_replaced_are_not_counted(files: Any) -> None:
    held = [finding(status="confirmed"), finding(id="APP-2", status="confirmed", criterion="DEP", signs=["DEP-N1"])]
    for one in held:
        one["rework"] = assess.rework.size_of(files, one)
    parts = [{"id": "app", "verdict": {"verdict": "rewrite"}, "rework": {"source_files": 40}}]
    owner_of = {"app/main.py": "app", "app/names.py": "rest"}
    result = assess.rework.scope_of_work(files, {}, owner_of, parts, {"APP-1", "APP-2"}, held)
    rows = result["code_to_change"]["without_tests"]["rows"]
    assert (rows["rewrite"]["lines"], rows["before_new_features"]["lines"], rows["stays"]["lines"]) == (8, 0, 1)
    assert result["parts_to_rewrite"] == {"app": 40}
    assert result["before_new_features"]["fixes"] == 1, "the old platform concerns the whole project"


def shop(**lines: int) -> assess.parts.Files:
    kinds = {"test": "test", "package": "manifest"}
    entries = [
        {"file": f"{name}.js", "kind": kinds.get(name.split("_")[0], "source"), "lines": count}
        for name, count in lines.items()
    ]
    entries.append({"file": "client.js", "kind": "source", "lines": 5000, "generated": True})
    found = assess.parts.Files({"files": entries, "repositories": []})
    found.path = lambda name: Path(name) if name in found.entries else None
    return found


def fix(*places: str, new_files: int = 0) -> dict[str, Any]:
    return finding(change={"files": list(places), "new_files": new_files, "edit": "lines", "breaks": [], "tests": "no"})


def drawing(files: assess.parts.Files, now: list[Any], later: list[Any], left_out: list[str] | None = None) -> Any:
    return assess.diagram.code_to_change(files, set(), left_out or [], now, later)


def test_every_line_is_drawn_once_and_first_things_first() -> None:
    now, later = [fix("pay.js:1-20"), fix("pay.js:11-30")], [fix("pay.js:21-40", "cart.js:5")]
    drawn = drawing(shop(pay=100, cart=300), now, later)["without_tests"]
    assert drawn["lines"] == 400, "generated code is not counted"
    assert drawn["rows"] == {
        "before_new_features": {"lines": 30, "files": 1, "percent": "7.5"},
        "can_wait": {"lines": 11, "files": 1, "percent": "2.8"},
        "stays": {"lines": 359, "files": 0, "percent": "89.8"},
    }


def test_tests_and_settings_stay_outside() -> None:
    files = shop(pay=100, test_pay=300, package=20)
    drawn = drawing(files, [fix("pay.js:1-10", "test_pay.js:1-2", "package.js:3", new_files=2)], [])
    assert drawn["without_tests"]["rows"]["before_new_features"]["lines"] == 10
    outside = drawn["not_in_the_chart"]
    assert outside["new_files"]["before_new_features"] == 2
    assert outside["settings_and_documents"]["before_new_features"] == 1
    assert drawing(shop(package=9), [], [])["without_tests"] is None


def test_a_tiny_share_is_not_shown_as_zero() -> None:
    drawn = drawing(shop(pay=90_000, cart=10), [fix("cart.js:1")], [fix("cart.js:2")])["without_tests"]
    assert [row["percent"] for row in drawn["rows"].values()] == ["<0.1", "<0.1", ">99.9"]


def test_a_side_that_was_left_out_is_not_counted() -> None:
    assert drawing(shop(pay=100, cart=300), [], [], ["cart.js"])["without_tests"]["lines"] == 100


def test_a_file_named_without_lines_counts_in_full_and_is_reported() -> None:
    drawn = drawing(shop(pay=100), [fix("pay.js")], [])
    assert drawn["without_tests"]["rows"]["before_new_features"]["lines"] == 100 and drawn["named_without_lines"] == 1


def test_tests_that_change_with_the_code_do_not_make_a_fix_larger() -> None:
    result = assess.rework.size_of(shop(pay=100, test_pay=300), fix("pay.js:1-10", "test_pay.js:1-5"))
    assert (result["size"], result["files"], result["lines"]) == ("spot", 2, 15)


@pytest.mark.parametrize("written", ["61742", "61 742", "61,742", "61.742", "61\u00a0742"])
def test_numbers_of_the_summary_may_have_separators(written: str) -> None:
    rows = {"stays": {"lines": 61742, "files": 61742, "percent": "6.2"}}
    drawn = {"without_tests": {"lines": 61742, "rows": rows}}
    scope = {"code_to_change": drawn, "before_new_features": {"fixes": 0}, "can_wait": {"fixes": 0}}
    assert not any(assess.report.summary_errors(f"{written} lines 6,2%", scope).values())
    assert all(assess.report.summary_errors("61 743 lines 6.3%", scope).values())
