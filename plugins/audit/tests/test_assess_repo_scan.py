"""The scanner of the assess-repo skill: files, git, analyzers, coverage, support dates and the test runner."""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path
from typing import Any

import assess.prepare
import pytest
import scan.coverage
import scan.git
import scan.inventory
import scan.model
import scan.parsers
import scan.patterns
import scan.running
import scan.support
import scan.tools
from assess_repo_helpers import KEY, answers, commit, finding, git, planned, run


def test_inventory_sorts_files_and_names_what_it_skipped(project: Path, tmp_path: Path) -> None:
    _, summary = run("scan_repo", "inventory", project, "--out", tmp_path / "out")
    assert summary["infrastructure"] == ["deploy/production.env"]
    assert summary["skipped_folders"] == ["my-env/", "node_modules/"]
    assert summary["text_that_addresses_reviewers"] == ["README.md:1"]
    assert "all files in the folder were taken" in summary["repositories"][0]["git"]["note"]


def test_results_inside_the_repository_are_not_assessed_or_seen_as_a_change(project: Path) -> None:
    out = project / "repo-assessment-2026-01-02"
    run("scan_repo", "inventory", project, "--out", out)
    (out / "report.md").write_text("x")
    assert run("scan_repo", "verify", "--out", out) == (0, {"changed": [], "added": [], "removed": []})
    (project / "README.md").write_text("changed")
    assert run("scan_repo", "verify", "--out", out)[1]["changed"] == ["README.md"]


def test_only_the_last_commit_is_assessed(project: Path, tmp_path: Path) -> None:
    (project / ".gitignore").write_text(".env\nnotes/\nnode_modules/\nmy-env/\n.copies/\n")
    commit(project)
    git(project, "worktree", "add", "-q", ".copies/other")
    (project / ".env").write_text(f"API_KEY={KEY}\n")
    (project / "app" / "new.py").write_text("x = 1\n")
    (project / "README.md").write_text("changed\n")
    _, summary = run("scan_repo", "inventory", project, "--out", tmp_path / "out")
    names = {entry["file"] for entry in json.loads((tmp_path / "out" / "inventory.json").read_text())["files"]}
    assert not {".env", "app/new.py"} & names and {"app/main.py", "deploy/production.env"} <= names
    assert not [name for name in names if name.startswith(".copies")]
    assert ".copies/other/" in summary["skipped_folders"] and summary["repositories"][0]["not_in_last_commit"] == 2
    assert summary["repositories"][0]["git"]["changed_since_commit"] == ["README.md"]
    assert run("scan_repo", "verify", "--out", tmp_path / "out")[0] == 0
    (project / "app" / "left_behind.py").write_text("x")
    assert run("scan_repo", "verify", "--out", tmp_path / "out")[1]["added"] == ["app/left_behind.py"]


def test_files_of_a_submodule_belong_to_the_commit(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rows = "\0".join(["100644 blob 1\tapp/main.py", "160000 commit 2\tlibs/shared", ""])
    monkeypatch.setattr(scan.git, "ask_git", lambda *words: rows)
    inside = scan.git.in_last_commit(project, {"commit": "3"})
    assert inside("app/main.py") and inside("libs/shared/a.py") and not inside("libs/other.py")


def test_repositories_may_not_overlap(project: Path) -> None:
    with pytest.raises(SystemExit, match="lies inside"):
        scan.inventory.named_repositories([project, project / "app"])
    names = [item["name"] for item in scan.inventory.named_repositories([Path("/a/api"), Path("/b/api")])]
    assert names == ["api", "api-2"]


def test_several_repositories_are_one_assessment(project: Path, tmp_path: Path) -> None:
    web = tmp_path / "web"
    web.mkdir()
    (web / "page.js").write_text("fetch('/pay')\n")
    out = tmp_path / "out"
    _, summary = run("scan_repo", "inventory", project, web, "--out", out)
    assert [item["prefix"] for item in summary["repositories"]] == ["shop/", "web/"]
    names = {entry["file"] for entry in json.loads((out / "inventory.json").read_text())["files"]}
    assert {"shop/app/main.py", "web/page.js"} <= names
    part = {"id": "app", "prefix": "APP", "paths": ["shop/app/", "web/"], "criteria": ["ERR"]}
    (out / "plan.json").write_text(json.dumps({"language": "English", "components": [part]}))
    run("scan_repo", "analyze", "--out", out, "--timeout", 60, "--offline")
    run("assessment", "prepare", "--out", out)
    task = json.loads((out / "tasks" / "app.json").read_text())
    assert task["repositories"] == {"shop": str(project), "web": str(web)} and "repository" not in task
    place = {"file": "web/page.js", "lines": "1", "quote": "fetch('/pay')"}
    change = {"files": ["web/page.js:1"], "edit": "lines", "breaks": [], "tests": "no"}
    (out / "agents").mkdir()
    signs = {sign: {**item, "evidence": ["web/page.js:1"]} for sign, item in answers("ERR", N1="yes").items()}
    result = {"signs": signs, "findings": [finding(evidence=[place], change=change)]}
    result["files_read"] = [item["file"] for item in task["must_read"]]
    (out / "agents" / "app.json").write_text(json.dumps(result))
    assert run("assessment", "check", "--out", out)[1]["parts"]["app"]["errors"] == []
    (web / "page.js").write_text("changed")
    assert run("scan_repo", "verify", "--out", out)[1]["changed"] == ["web/page.js"]


def test_every_run_without_a_named_folder_gets_a_new_one(project: Path) -> None:
    first, second = (Path(run("scan_repo", "inventory", project)[1]["results"]) for _ in range(2))
    assert first.parent == second.parent == project and second.name == f"{first.name}-2"
    assert not any(
        "repo-assessment" in entry["file"] for entry in json.loads((second / "inventory.json").read_text())["files"]
    )


def test_the_rules_leave_with_the_last_step(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [])
    assert (out / "rules" / "bug-guide.md").is_file()
    run("scan_repo", "verify", "--out", out)
    assert not (out / "rules").exists() and (out / "plan.json").is_file()


def test_absent_tools_are_recorded_and_the_scan_goes_on(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "out"
    run("scan_repo", "inventory", project, "--out", out)
    monkeypatch.setattr(shutil, "which", lambda name: None)
    scanned = scan.running.analyze(json.loads((out / "inventory.json").read_text()), 5)
    status = {record["tool"]: record["status"] for record in scanned["tools"]}
    assert status["trivy"] == status["lizard"] == "not installed"
    assert status["hadolint"] == "nothing to check"
    assert scanned["hits"] == [] and all(record["finds"] for record in scanned["tools"])


def test_parsers_keep_no_value_of_a_secret(project: Path, tmp_path: Path) -> None:
    context = scan.model.Context(project, tmp_path, [], [], {}, 5)
    found = [
        {
            "RuleID": "key",
            "File": str(project / "a.env"),
            "StartLine": 1,
            "EndLine": 1,
            "Match": KEY,
            "Secret": KEY,
            "Description": "Key",
        }
    ]
    hits, _ = scan.parsers.parse_gitleaks(context, json.dumps(found))
    assert hits[0]["file"] == "a.env" and KEY not in json.dumps(hits)


def test_records_of_one_tool_are_joined_over_repositories() -> None:
    ran = {"tool": "trivy", "status": "ran", "checked": 3, "notes": ["old"]}
    joined = scan.running.one_record([("api", ran), ("web", {"tool": "trivy", "status": "nothing to check"})])
    assert joined["status"] == "ran" and joined["checked"] == 3
    assert joined["by_repository"] == {"api": "ran", "web": "nothing to check"}


PRODUCTS = {
    "generated_at": "2026-12-25T16:53:57+00:00",
    "result": [
        {
            "name": "nodejs",
            "label": "Node.js",
            "aliases": ["node"],
            "releases": [
                {"name": "26", "isEol": False, "eolFrom": "2029-04-30"},
                {"name": "18", "isEol": True, "eolFrom": "2025-04-30", "eoesFrom": "2028-01-01"},
                {"name": "x", "isEol": False, "eolFrom": None},
            ],
        }
    ],
}


def test_dates_of_end_of_support_are_downloaded_and_reach_the_infrastructure_task(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = planned(project, tmp_path, [])
    monkeypatch.setattr(scan.support, "download_support_dates", lambda: PRODUCTS)
    assert scan.support.save_support_dates(out, offline=False)["taken_on"] == "2026-12-25"
    line = next(row for row in (out / "end-of-support.json").read_text().splitlines() if "node" in row)
    assert '"Node.js"' in line and '"26": "2029-04-30"' in line and '"x": "supported, no date"' in line
    assert '"18": {"ends": "2025-04-30", "paid_extension_ends": "2028-01-01"}' in line
    plan = json.loads((out / "plan.json").read_text())
    (out / "plan.json").write_text(json.dumps({**plan, "infrastructure": {"id": "infrastructure", "prefix": "INF"}}))
    run("assessment", "prepare", "--out", out)
    task = json.loads((out / "tasks" / "infrastructure.json").read_text())
    assert task["support_dates"] == str(out / "end-of-support.json")


@pytest.mark.parametrize("answer", [OSError("no network"), ValueError("not JSON"), {"message": "moved"}])
def test_without_the_dates_the_run_goes_on(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, answer: Any) -> None:
    def download() -> Any:
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(scan.support, "download_support_dates", download)
    assert scan.support.save_support_dates(tmp_path, offline=False)["status"] == "not downloaded"
    assert assess.prepare.support_dates(tmp_path) is None


REPORTS = {
    "coverage/coverage-summary.json": json.dumps(
        {"total": {"lines": {}}, "/elsewhere/shop/app/main.py": {"lines": {"total": 4, "covered": 3}}}
    ),
    "coverage/lcov.info": "SF:app/main.py\nDA:1,1\nDA:2,1\nDA:3,0\nDA:4,5\nend_of_record\n",
    "coverage.xml": '<class name="main" filename="app/main.py"><lines><line number="1" hits="1"/>'
    '<line number="2" hits="1"/><line number="3" hits="0"/><line number="4" hits="2"/></lines></class>',
    "target/site/jacoco/jacoco.xml": '<package name="app"><sourcefile name="main.py"><line nr="1"/>'
    '<counter type="LINE" missed="1" covered="3"/></sourcefile></package>',
}


@pytest.mark.parametrize("name", REPORTS)
def test_ready_made_coverage_reaches_the_task(project: Path, tmp_path: Path, name: str) -> None:
    (project / name).parent.mkdir(parents=True, exist_ok=True)
    (project / name).write_text(REPORTS[name])
    out = planned(project, tmp_path, [])
    _, found = run("scan_repo", "analyze", "--out", out, "--timeout", 60, "--offline")
    assert [(item["report"], item["percent"], item["files_matched"]) for item in found["coverage"]] == [(name, 75.0, 1)]
    run("assessment", "prepare", "--out", out)
    task = json.loads((out / "tasks" / "app.json").read_text())
    assert task["must_read"][0]["covered_percent"] == 75.0 and task["coverage_reports"][0]["date"]


def test_tests_run_in_a_copy_and_leave_the_repository_alone(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [], answers("ERR"))
    command = f"echo x > made.txt; mkdir coverage; printf '{REPORTS['coverage/lcov.info']}' > coverage/lcov.info"
    _, [record] = run("run_tests", project, "--out", out, "--command", command)
    assert (record["result"], record["coverage_reports"]) == ("passed", ["coverage/lcov.info"])
    assert not (project / "made.txt").exists() and not (project / "coverage").exists()
    _, found = run("scan_repo", "analyze", "--out", out, "--timeout", 60, "--offline")
    assert found["coverage"][0]["from"] == "the run of this assessment" and not (out / "test-run").exists()
    run("assessment", "prepare", "--out", out)
    verdict = run("assessment", "grade", "--out", out)[1]["components"]["app"]["verdict"]
    assert (verdict["verdict"], verdict["conditions"]) == ("keep", ["the build passes"])
    assert run("scan_repo", "verify", "--out", out)[0] == 0


def test_failed_tests_keep_the_condition_and_hide_secrets(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CLOUD_TOKEN", KEY)
    commit(project)
    out = planned(project, tmp_path, [], answers("ERR"))
    command = 'K=$(sed -n s/API_KEY=//p deploy/production.env); echo "postgres://shop:$K@db $K [$CLOUD_TOKEN]"; exit 3'
    _, [record] = run("run_tests", project, "--out", out, "--command", command)
    assert (record["result"], record["exit_code"]) == ("failed", 3)
    assert KEY not in json.dumps(record) and record["last_lines"][0].endswith("[]"), "no variable of the caller"
    verdict = run("assessment", "grade", "--out", out)[1]["components"]["app"]["verdict"]
    assert verdict["conditions"] == ["the build and the tests pass"]
    _, [slow] = run("run_tests", project, "--out", out, "--command", "sleep 9", "--timeout", 0.5)
    assert slow["result"] == "timed out"


def files_after(project: Path, out: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    _, summary = run("scan_repo", "inventory", project, "--out", out)
    return summary, {entry["file"]: entry for entry in json.loads((out / "inventory.json").read_text())["files"]}


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("web/src/components/charts/LineChart.tsx", "source"),
        ("app/ops/refund.py", "source"),
        ("infra/stack.ts", "infrastructure"),
        ("services/api/deploy/release.sh", "infrastructure"),
        ("services/api/charts/values.yaml", "infrastructure"),
    ],
)
def test_a_program_is_infrastructure_only_in_a_folder_at_the_top(name: str, kind: str) -> None:
    assert scan.inventory.kind_of(name, "x = 1\n") == kind


def test_committed_code_in_a_folder_named_build_is_read(project: Path, tmp_path: Path) -> None:
    for folder in ("app/build", "vendor/library", "app/coverage"):
        (project / folder).mkdir(parents=True)
        (project / folder / "code.py").write_text("x = 1\n")
    commit(project)
    (project / "app" / "target").mkdir()
    (project / "app" / "target" / "made.py").write_text("x = 1\n")
    summary, files = files_after(project, tmp_path / "out")
    assert "app/build/code.py" in files and not {"vendor/library/code.py", "app/target/made.py"} & files.keys()
    assert summary["committed_but_skipped"]["vendor/"] == 1 and summary["committed_but_skipped"]["app/coverage/"] == 1
    assert run("scan_repo", "verify", "--out", tmp_path / "out")[0] == 0


def test_migrations_of_django_are_read(project: Path, tmp_path: Path) -> None:
    (project / "app" / "migrations").mkdir()
    for name, first in (
        ("0001_initial.py", "# Generated by Django 4.2 on 2024-01-01"),
        ("2_x.py", "# Generated by Tool"),
    ):
        (project / "app" / "migrations" / name).write_text(f"{first}\nx = 1\n")
    _, files = files_after(project, tmp_path / "out")
    assert "generated" not in files["app/migrations/0001_initial.py"] and files["app/migrations/2_x.py"]["generated"]


def test_trivy_without_a_database_still_looks_for_the_rest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(scan.tools.Path, "home", lambda: tmp_path)
    context = scan.model.Context(tmp_path, tmp_path, [], [], {}, 5)
    scanners = lambda: scan.tools.trivy_command(context, [])[
        scan.tools.trivy_command(context, []).index("--scanners") + 1
    ]
    assert scanners() == "misconfig,secret,license"
    (tmp_path / ".cache" / "trivy" / "db").mkdir(parents=True)
    (tmp_path / ".cache" / "trivy" / "db" / "metadata.json").write_text("{}")
    assert scanners() == "vuln,misconfig,secret,license"


def test_osv_scanner_gets_the_folder_of_its_database(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub = tmp_path / "bin" / "osv-scanner"
    stub.parent.mkdir()
    stub.write_text(
        '#!/bin/sh\ntest "$OSV_SCANNER_LOCAL_DB_CACHE_DIRECTORY" = /databases || exit 9\necho \'{"results": []}\'\n'
    )
    stub.chmod(0o755)
    monkeypatch.setenv("PATH", f"{stub.parent}:{scan.tools.os.environ['PATH']}")
    monkeypatch.setenv("OSV_SCANNER_LOCAL_DB_CACHE_DIRECTORY", "/databases")
    entries = [{"file": "app/main.py", "kind": "source"}]
    tool = next(tool for tool in scan.tools.TOOLS if tool.binary == "osv-scanner")
    (tmp_path / "home").mkdir()
    record = scan.running.run_tool(tool, scan.model.Context(project, tmp_path / "home", entries, [], {}, 5))
    assert record["status"] == "ran", record


def test_a_large_report_of_coverage_is_read(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lines = "".join(f'<line number="{number}" hits="1"/>' for number in range(1, 80_000))
    text = f'<coverage><class filename="app/main.py"><lines>{lines}</lines></class></coverage>'
    (project / "coverage.xml").write_text(text)
    entries = [{"file": "app/main.py"}]
    assert scan.coverage.read_coverage(project, entries)[0]["files_matched"] == 1 and len(text) > 2_000_000
    monkeypatch.setattr(scan.coverage, "REPORT_LIMIT", 1000)
    assert scan.coverage.read_coverage(project, entries)[0]["unreadable"] == "too large"


@pytest.mark.parametrize(
    "text",
    [
        " ".join((["value"] * 48 + ["from", "use", "SELECT"]) * 600),
        "\n" * 100_000,
        "x" * 200_000,
        "from " * 40_000,
        "SELECT " * 30_000,
    ],
    ids=["one long line", "empty lines", "one word", "from", "select"],
)
def test_no_text_makes_the_inventory_slow(text: str) -> None:
    start = time.process_time()
    for pattern in scan.patterns.SIGNALS.values():
        pattern.search(text)
    assert time.process_time() - start < 3


def test_the_signals_still_find_what_they_name() -> None:
    model, database = scan.patterns.SIGNALS["language model"], scan.patterns.SIGNALS["database"]
    for text in ("\n\n  from openai import OpenAI", 'import (\n\tai "github.com/tmc/langchaingo/llms"\n)'):
        assert model.search(text), text
    assert database.search("SELECT id, name FROM users") and not database.search("SELECT\nFROM")
