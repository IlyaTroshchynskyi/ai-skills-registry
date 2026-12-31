"""What the agents of the assess-repo skill get, and the checks of what they write."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import assess.checking
import assess.constants
import assess.masking
import assess.parts
import assess.validation
import pytest
from assess_repo_helpers import KEY, SKILL, finding, graded, planned, run, two_parts


def test_task_has_the_signs_of_the_rubric_and_only_files_worth_reading(project: Path, tmp_path: Path) -> None:
    task = json.loads((planned(project, tmp_path, []) / "tasks" / "app.json").read_text())
    assert task["signs"] == assess.parts.rubric_signs("code")["ERR"]
    assert [item["file"] for item in task["must_read"]] == ["app/main.py"]
    assert task["other_files"] == {"app/": 1}


def test_must_read_takes_folders_and_leaves_tests_to_a_search(project: Path, tmp_path: Path) -> None:
    (project / "app" / "test_main.py").write_text("def test_pay(): assert True\n")
    out = planned(project, tmp_path, [])
    plan = json.loads((out / "plan.json").read_text())
    plan["components"][0]["must_read"] = ["app/"]
    (out / "plan.json").write_text(json.dumps(plan))
    run("assessment", "prepare", "--out", out)
    task = json.loads((out / "tasks" / "app.json").read_text())
    assert [item["file"] for item in task["must_read"]] == ["app/main.py", "app/names.py"]
    assert task["tests"] == {"app/": 1}


def test_a_side_that_was_left_out_reaches_no_task(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [])
    plan = json.loads((out / "plan.json").read_text())
    plan["left_out"] = [{"path": "app/names.py", "why": "asked"}]
    (out / "plan.json").write_text(json.dumps(plan))
    _, answer = run("assessment", "prepare", "--out", out)
    task = json.loads((out / "tasks" / "app.json").read_text())
    assert task["other_files"] == {} and answer["source_files_in_no_component"] == []
    assert task["left_out"] == plan["left_out"]


def test_a_file_belongs_to_the_part_with_the_longest_path(files: Any) -> None:
    plan = {"components": [{"id": "rest", "paths": ["app/"]}, {"id": "names", "paths": ["app/names.py"]}]}
    assert assess.parts.owners(files, plan) == {"app/main.py": "rest", "app/names.py": "names"}


def test_the_first_part_of_the_plan_writes_shared_findings(project: Path, tmp_path: Path) -> None:
    out = two_parts(project, tmp_path, [])
    owns = lambda name: json.loads((out / "tasks" / f"{name}.json").read_text())["writes_shared_findings_with"]
    assert (owns("app"), owns("names")) == (["names"], [])


def test_agents_get_the_rules_from_the_results_folder(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [])
    named = [Path(name) for name in json.loads((out / "tasks" / "app.json").read_text())["read_first"]]
    assert [name.name for name in named] == ["assessor-guide.md", "verdict-rules.md", "rubric-code.md"]
    assert all(name.parent == out / "rules" for name in named)
    assert named[2].read_text() == (SKILL / "references" / "rubric-code.md").read_text()


def test_setup_is_assessed_once_with_the_infrastructure() -> None:
    codes = lambda part: {sign[:3] for sign in assess.parts.expected_signs(part)}
    setup = set(assess.constants.SETUP)
    assert setup <= codes({"id": "infrastructure"}) and not setup & codes({"id": "app"})
    assert assess.parts.rules_for({"id": "infrastructure"})[2:] == ["rubric-infra.md", "rubric-code.md"]
    assert assess.parts.rules_for({"id": "app"})[2:] == ["rubric-code.md"]


def without_infrastructure(project: Path, tmp_path: Path, *findings: dict[str, Any], **changed: Any) -> Path:
    """Plan two parts and no infrastructure. The first assessor also answers for the whole project."""
    (project / "package-lock.json").write_text("{}\n")
    (project / "deploy" / "Dockerfile").write_text("FROM node:18\n")
    (project / ".github" / "workflows").mkdir(parents=True)
    (project / ".github" / "workflows" / "ci.yml").write_text("on: push\n")
    (project / ".dockerignore").write_text(".git\n")
    (project / "deploy" / "main.tf").write_text("terraform {}\n")
    (project / ".gitlab-ci.yml").write_text("test:\n  script: make test\n")
    out = tmp_path / "out"
    run("scan_repo", "inventory", project, "--out", out)
    parts = [
        {"id": "app", "prefix": "APP", "paths": ["app/main.py"]},
        {"id": "names", "prefix": "NAM", "paths": ["app/names.py"]},
    ]
    (out / "plan.json").write_text(json.dumps({"language": "English", "components": parts, "infrastructure": None}))
    leads = [
        {"kind": "vulnerability", "file": "package-lock.json", "line": 1, "end": 1},
        {"kind": "secret", "file": "deploy/production.env", "line": 1, "end": 1},
        {"kind": "configuration", "file": "deploy/Dockerfile", "line": 1, "end": 1},
    ]
    (out / "scan.json").write_text(json.dumps({"hits": leads, "tools": []}))
    run("assessment", "prepare", "--out", out)
    good = {"S": "yes", "A": "yes", "N": "no", "M": "no"}
    for name in ("app", "names"):
        task = json.loads((out / "tasks" / f"{name}.json").read_text())
        signs = {sign: {"answer": good[sign[4]], "evidence": ["app/main.py:1"], "note": "x"} for sign in task["signs"]}
        signs |= {sign: item for sign, item in changed.get(name, {}).items()}
        result = {"signs": signs, "findings": list(findings) if name == "app" else []}
        result["files_read"] = [item["file"] for item in task["must_read"]]
        (out / "agents").mkdir(exist_ok=True)
        (out / "agents" / f"{name}.json").write_text(json.dumps(result))
    return out


def test_without_infrastructure_the_first_part_takes_the_setup(project: Path, tmp_path: Path) -> None:
    out = without_infrastructure(project, tmp_path)
    first, second = (json.loads((out / "tasks" / f"{name}.json").read_text()) for name in ("app", "names"))
    codes = lambda task: {sign[:3] for sign in task["signs"]}
    assert set(assess.constants.ALWAYS) <= codes(first) and not set(assess.constants.ALWAYS) & codes(second)
    assert not {"IAC", "REL", "BAK", "EOL"} & codes(first)
    assert {item["kind"] for item in first["leads"]} == {"vulnerability", "secret", "configuration"}
    assert second["leads"] == []
    names = {item["file"] for item in first["must_read"]}
    of_project = {"README.md", "deploy/production.env", "deploy/Dockerfile", ".dockerignore"}
    assert names == {"app/main.py", *of_project, ".gitlab-ci.yml", ".github/workflows/ci.yml"}
    assert first["other_files"] == {"deploy/": 1}, "main.tf is only searched"
    assert not first["infrastructure_is_assessed"]
    assert first["setup_belongs_to"] == second["setup_belongs_to"] == "app"
    assert [Path(name).name for name in first["read_first"]][2:] == ["rubric-code.md", "rubric-infra.md"]
    assert [Path(name).name for name in second["read_first"]][2:] == ["rubric-code.md"]
    assert run("assessment", "check", "--out", out)[0] == 0


def test_an_old_platform_does_not_spoil_the_verdict_of_the_first_part(project: Path, tmp_path: Path) -> None:
    old = finding(criterion="DEP", signs=["DEP-N1"], kind="tech debt/maintenance", severity="medium")
    out = without_infrastructure(project, tmp_path, old, app={"DEP-N1": {"answer": "yes"}})
    result = graded(out, "confirmed")
    verdicts = {name: part["verdict"]["verdict"] for name, part in result["components"].items()}
    assert verdicts == {"app": "keep", "names": "keep", "project": "rework"}
    assert result["system"]["verdict"] == "rework" and "DEP" not in result["components"]["app"]["levels"]
    saved = json.loads((out / "assessment.json").read_text())
    assert saved["infrastructure"].startswith("not assessed")


def test_one_finding_may_answer_for_the_part_and_for_the_project(project: Path, tmp_path: Path) -> None:
    both = finding(signs=["ERR-N1", "DOC-N1"], severity="medium")
    bad = {"ERR-N1": {"answer": "yes"}, "DOC-N1": {"answer": "yes"}}
    out = without_infrastructure(project, tmp_path, both, app=bad)
    result = run("assessment", "grade", "--out", out)[1]["components"]
    assert result["app"]["levels"]["ERR"] == result["project"]["levels"]["DOC"] == "Needs Improvement"


def test_vulnerabilities_of_lock_files_reach_the_infrastructure_assessor(project: Path, tmp_path: Path) -> None:
    out = without_infrastructure(project, tmp_path)
    plan = json.loads((out / "plan.json").read_text())
    (out / "plan.json").write_text(json.dumps({**plan, "infrastructure": {"id": "infrastructure", "prefix": "INF"}}))
    run("assessment", "prepare", "--out", out)
    leads = json.loads((out / "tasks" / "infrastructure.json").read_text())["leads"]
    assert "package-lock.json" in {item["file"] for item in leads}
    assert json.loads((out / "tasks" / "app.json").read_text())["leads"] == []


def test_check_accepts_a_finding_whose_quote_is_in_its_lines(project: Path, tmp_path: Path) -> None:
    code, report = run("assessment", "check", "--out", planned(project, tmp_path, [finding()]))
    assert code == 0 and report["parts"]["app"]["errors"] == []


@pytest.mark.parametrize(
    ("changed", "message"),
    [
        ({"evidence": []}, "no field evidence"),
        ({"evidence": [{"file": "app/none.py", "lines": "1", "quote": "x"}]}, "no such file"),
        ({"evidence": [{"file": "../secret", "lines": "1", "quote": "x"}]}, "no such file"),
        ({"evidence": [{"file": "app/main.py", "lines": "90", "quote": "x"}]}, "has 8 lines"),
        (
            {"evidence": [{"file": "app/main.py", "lines": "1-2", "quote": "except Exception:"}]},
            "the quote is not in these lines, see [7]",
        ),
        ({"confidence": "low"}, "low confidence cannot support"),
        ({"id": "X-1"}, "the id must start with APP-"),
    ],
)
def test_check_refuses_a_finding_without_proof(
    project: Path, tmp_path: Path, changed: dict[str, Any], message: str
) -> None:
    out = planned(project, tmp_path, [finding(**changed)])
    code, report = run("assessment", "check", "--out", out)
    assert code == 1 and message in " ".join(report["parts"]["app"]["errors"])
    _, graded = run("assessment", "grade", "--out", out)
    assert graded["findings_by_status"] == {"dropped": 1}


def test_a_bad_answer_needs_a_finding(project: Path, tmp_path: Path) -> None:
    code, report = run("assessment", "check", "--out", planned(project, tmp_path, []))
    assert (
        code == 1
        and "ERR-N1: 'yes' needs a finding that names this sign, or an owner" in report["parts"]["app"]["errors"]
    )


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"files": ["app/none.py"]}, "no such files"),
        ({"files": []}, "name the files"),
        ({"files": ["app/main.py:7"], "edit": "big"}, "'edit' must be one of"),
        ({"files": ["app/main.py"]}, "name the lines that change"),
        ({"files": ["app/main.py:7-90"]}, "app/main.py has 8 lines, not 7-90"),
        ({"files": ["app/none.py:3"]}, "no such files"),
        ({"files": ["app/main.py:7"], "breaks": ["everything"]}, "'breaks' may hold only"),
    ],
)
def test_a_change_without_facts_is_refused(files: Any, change: dict[str, Any], message: str) -> None:
    full = {"edit": "lines", "breaks": [], "tests": "no", **change}
    assert message in " ".join(assess.validation.change_errors(files, full))


def test_coverage_comes_from_the_log_of_calls(project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out = planned(project, tmp_path, [])
    log = tmp_path / "home" / "projects" / "p" / "session-1" / "subagents" / "agent-1.jsonl"
    log.parent.mkdir(parents=True)
    calls = [
        {"type": "tool_use", "id": "1", "name": "Read", "input": {"file_path": str(out / "tasks" / "app.json")}},
        {
            "type": "tool_use",
            "id": "2",
            "name": "Read",
            "input": {"file_path": str(project / "app/main.py"), "offset": 1, "limit": 3},
        },
    ]
    log.write_text(json.dumps({"message": {"content": calls}}) + "\nnot json\n")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "home"))
    report = assess.checking.coverage(out, json.loads((out / "plan.json").read_text()), "session-1")["app"]
    assert report["source"] == "log of tool calls" and report["opened_in_part"] == ["app/main.py"]


def test_only_a_quote_with_the_value_of_a_secret_must_be_masked(project: Path, tmp_path: Path) -> None:
    place = {"file": "deploy/production.env", "lines": "1-2"}
    changed = {"criterion": "SCR", "signs": ["SCR-M1"]}
    files = assess.parts.Files({"files": [], "repositories": [{"name": "shop", "path": str(project), "prefix": ""}]})
    errors = lambda quote: assess.validation.evidence_errors(
        files, finding(**changed, evidence=[{**place, "quote": quote}])
    )
    assert errors("REGION=eu-west-1") == [] and "must be [masked]" in errors(f"API_KEY={KEY}")[0]


def test_a_secret_is_masked_everywhere_in_the_results(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [finding(claim=f"the key {KEY} is in the repository")])
    scanned = {"hits": [{"kind": "secret", "file": "deploy/production.env", "line": 1, "end": 1}], "tools": []}
    (out / "scan.json").write_text(json.dumps(scanned))
    _, report = run("assessment", "check", "--out", out)
    assert report["masked_in_files"] == ["agents/app.json"]
    assert KEY not in (out / "agents" / "app.json").read_text()


def test_password_in_a_connection_string_counts_as_a_value() -> None:
    assert assess.masking.values_in(f"DATABASE_URL=postgresql://shop:{KEY}@db.example.com:5432/shop") == {KEY}
    for line in ("region: eu-west-1", "uses: actions/checkout@v4", "FROM python:3.9-slim", "KEY=${STRIPE_KEY_2}"):
        assert assess.masking.values_in(line) == set(), line
    token = "0f8fad5b-d9cb-469f-a165-70867728950e"
    assert assess.masking.values_in(f"token: {token}") == {token}
