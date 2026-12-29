"""A merge of findings removes a repetition. It must never improve a verdict."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import assess.merging
import pytest
from assess_repo_helpers import answers, finding, planned, run

PLAN = {"components": [{"id": "app"}, {"id": "names"}, {"id": "tools", "on_main_path": False}]}


def merged(asked: dict[str, str], *findings: dict[str, Any], results: dict[str, Any] | None = None) -> Any:
    held = [{"status": "confirmed", **one} for one in findings]
    return assess.merging.accepted_merges(asked, PLAN, results or {}, held)


def two(**changed: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    return finding(), finding(**{"id": "NAM-1", "component": "names", **changed})


@pytest.mark.parametrize("changed", [{}, {"severity": "critical"}, {"signs": ["CHG-N2"]}, {"component": "app"}])
def test_a_repetition_is_merged(changed: dict[str, Any]) -> None:
    assert merged({"APP-1": "NAM-1"}, *two(**changed)) == ({"APP-1": "NAM-1"}, {})


@pytest.mark.parametrize(
    ("changed", "reason"),
    [
        ({"severity": "medium"}, "more severe"),
        ({"status": "rejected"}, "have to hold"),
        ({"component": "tools"}, "outside of the main scenario"),
        ({"id": "BUG-1"}, "is a bug"),
    ],
)
def test_a_merge_that_would_improve_a_verdict_is_ignored(changed: dict[str, Any], reason: str) -> None:
    other = two(**changed)[1]
    accepted, ignored = merged({"APP-1": other["id"]}, finding(), other)
    assert not accepted and reason in ignored["APP-1"]


def test_a_bug_may_go_into_a_finding() -> None:
    assert merged({"BUG-1": "APP-1"}, finding(), finding(id="BUG-1"))[0] == {"BUG-1": "APP-1"}


@pytest.mark.parametrize("sign", ["EVL-A1", "ARC-N1", "TST-A1", "ERR-M1"])
def test_a_sign_that_decides_a_verdict_is_not_lost(sign: str) -> None:
    one, other = two(severity="medium")
    one |= {"severity": "medium", "signs": [sign]}
    accepted, ignored = merged({"APP-1": "NAM-1"}, one, other)
    assert not accepted and sign in ignored["APP-1"]
    assert merged({"APP-1": "NAM-1"}, one, {**other, "signs": [sign]})[0]


def test_two_findings_cannot_disappear_in_each_other() -> None:
    accepted, ignored = merged({"APP-1": "NAM-1", "NAM-1": "APP-1"}, *two())
    assert not accepted and set(ignored) == {"APP-1", "NAM-1"}


def test_a_case_for_a_rewrite_keeps_its_finding() -> None:
    results = {"app": {"rewrite_case": {"cause": "R1", "findings": ["APP-1"]}}}
    assert "rewrite" in merged({"APP-1": "NAM-1"}, *two(), results=results)[1]["APP-1"]
    assert merged({"NAM-1": "APP-1"}, *two(), results=results)[0]


def test_a_serious_defect_still_decides_after_a_wrong_merge(project: Path, tmp_path: Path) -> None:
    small = finding(id="APP-2", signs=["ERR-N3"], severity="medium")
    out = planned(project, tmp_path, [finding(), small], answers("ERR", N1="yes", N3="yes"))
    (out / "decisions.json").write_text(json.dumps({"merge": {"APP-1": "APP-2"}}))
    (out / "review").mkdir()
    reviewed = [{"id": name, "answer": "confirmed", "reason": "r"} for name in ("APP-1", "APP-2")]
    (out / "review" / "review.json").write_text(json.dumps(reviewed))
    result = run("assessment", "grade", "--out", out)[1]
    assert result["components"]["app"]["verdict"]["verdict"] == result["system"]["verdict"] == "rework"
    assert "more severe" in result["merge_ignored"]["APP-1"]
