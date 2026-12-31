"""The build and the tests of an assessed project: in a copy, with services of their own, only on request."""

from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import common.services
import pytest
import run_tests
import scan.database
from assess_repo_helpers import KEY, SKILL, answers, commit, planned, run

DOCKER = """#!/bin/sh
echo "$@" >> "{log}"
case "$1" in
  run) case "$*" in *absent*) echo "No such image" >&2; exit 125;; esac; echo id;;
  port) echo "127.0.0.1:45678";;
  {more}
esac
"""


@pytest.fixture
def docker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    log = tmp_path / "docker.log"
    program(tmp_path, monkeypatch, "docker", DOCKER.format(log=log, more=""))
    return log


def program(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, text: str) -> None:
    folder = tmp_path / f"bin-{name}"
    folder.mkdir(exist_ok=True)
    (folder / name).write_text(text)
    (folder / name).chmod(0o755)
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")


def services_file(tmp_path: Path, image: str = "postgres:16") -> Path:
    database = {"name": "db", "image": image, "port": 5432, "settings": {"POSTGRES_PASSWORD": "x"}, "ready": "true"}
    settings = {"DATABASE_URL": "postgres://127.0.0.1:{port:db}/shop", "PORT": "{port:web}", "SAME": "{port:web}"}
    path = tmp_path / "services.json"
    path.write_text(json.dumps({"services": [database], "settings": settings}))
    return path


def conditions(out: Path) -> list[str]:
    return run("assessment", "grade", "--out", out)[1]["components"]["app"]["verdict"]["conditions"]


@pytest.mark.parametrize(
    ("commands", "no_build", "left"),
    [
        (["--build", "true"], False, ["the tests pass"]),
        (["--command", "true"], False, ["the build passes"]),
        (["--command", "true"], True, []),
        (["--build", "true", "--command", "true"], False, []),
        (["--build", "false", "--command", "true"], False, ["the build passes"]),
        (["--build", "false", "--command", "false"], True, ["the build and the tests pass"]),
    ],
)
def test_only_what_passed_leaves_the_conditions(
    commands: list[str], no_build: bool, left: list[str], project: Path, tmp_path: Path
) -> None:
    out = planned(project, tmp_path, [], answers("ERR"))
    plan = json.loads((out / "plan.json").read_text())
    (out / "plan.json").write_text(json.dumps({**plan, "no_build": no_build}))
    run("run_tests", project, "--out", out, *commands)
    assert conditions(out) == left


def test_the_tests_see_what_the_build_made(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [])
    _, records = run("run_tests", project, "--out", out, "--build", "echo x > built", "--command", "cat built")
    assert [(item["what"], item["result"]) for item in records] == [("build", "passed"), ("tests", "passed")]
    assert not (project / "built").exists()


def test_services_get_free_ports_and_are_removed(docker: Path, project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [])
    command = 'test "$DATABASE_URL" = postgres://127.0.0.1:45678/shop && test "$PORT" -gt 1 && test "$PORT" = "$SAME"'
    _, [record] = run("run_tests", project, "--out", out, "--command", command, "--services", services_file(tmp_path))
    assert (record["result"], record["services"], record["network"]) == ("passed", ["postgres:16"], "not blocked")
    calls = docker.read_text().splitlines()
    assert "--pull never -p 127.0.0.1::5432 -e POSTGRES_PASSWORD=x postgres:16" in calls[0]
    container = calls[0].split("--name ")[1].split()[0]
    assert calls[-1] == f"rm -f -v {container}"


def test_a_service_that_does_not_start_is_the_reason(docker: Path, project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [], answers("ERR"))
    file = services_file(tmp_path, "absent:1")
    _, records = run("run_tests", project, "--out", out, "--build", "true", "--command", "true", "--services", file)
    assert [item["result"] for item in records] == ["not started"] * 2 and "No such image" in records[0]["reason"]
    assert docker.read_text().splitlines()[-1].startswith("rm -f -v assess-db-")
    assert conditions(out) == ["the build and the tests pass"]


@pytest.mark.parametrize("text", ["[]", "{", '{"services": [{"name": "db"}]}', '{"services": 3}'])
def test_a_wrong_file_of_services_is_explained(text: str, tmp_path: Path) -> None:
    (tmp_path / "services.json").write_text(text)
    with pytest.raises(common.services.ServiceError, match="not in the expected form"):
        common.services.read_services(tmp_path / "services.json")


def test_an_image_cannot_be_an_option_of_docker(tmp_path: Path) -> None:
    with pytest.raises(common.services.ServiceError, match="strange name or image"):
        common.services.read_services(services_file(tmp_path, "--privileged"))


def test_settings_that_are_not_committed_stay_behind(project: Path, tmp_path: Path) -> None:
    (project / ".env.example").write_text("KEY=x\n")
    commit(project)
    (project / "app" / ".env").write_text(f"KEY={KEY}\n")
    (project / "node_modules" / ".env").write_text("x")
    out = planned(project, tmp_path, [])
    command = "test ! -e app/.env && test -e .env.example && test -e node_modules/.env && test -e deploy/production.env"
    _, [record] = run("run_tests", project, "--out", out, "--command", command)
    assert (record["result"], record["settings_left_out"]) == ("passed", ["app/.env"])


def test_the_copy_holds_the_commit_and_the_packages(project: Path, tmp_path: Path) -> None:
    commit(project)
    for name in (".cache/old/app", ".cache/old/node_modules", "app/node_modules"):
        (project / name).mkdir(parents=True)
        (project / name / "x.txt").write_text("x")
    (project / "app" / "local.txt").write_text("x")
    out = planned(project, tmp_path, [])
    command = "test ! -e .cache && test ! -e app/local.txt && test -e app/node_modules/x.txt && test -e app/main.py"
    _, [record] = run("run_tests", project, "--out", out, "--command", command)
    assert record["result"] == "passed"


def test_without_git_only_examples_of_settings_are_copied(tmp_path: Path) -> None:
    project = tmp_path / "plain"
    project.mkdir()
    for name in ("main.py", ".env", ".env.example"):
        (project / name).write_text("x")
    run("scan_repo", "inventory", project, "--out", tmp_path / "out")
    command = "test -e main.py && test -e .env.example && test ! -e .env"
    _, [record] = run("run_tests", project, "--out", tmp_path / "out", "--command", command)
    assert (record["result"], record["settings_left_out"]) == ("passed", [".env"])


def test_the_whole_output_is_kept_without_secrets(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [])
    command = f"echo FAIL first; seq 100; echo password: {KEY}; exit 1"
    _, [record] = run("run_tests", project, "--out", out, "--command", command)
    kept = Path(record["output"]).read_text()
    assert "FAIL first" in kept and "FAIL first" not in record["last_lines"] and KEY not in kept
    [stored] = json.loads((out / "tests.json").read_text())
    assert stored["output"] == record["output"] and "last_lines" not in stored


def test_a_check_of_dependencies_has_the_network_and_no_verdict_of_its_own(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [], answers("ERR"))
    command = "echo GHSA-7fh5-64p2-3v2j; exit 1"
    _, [tests, audit] = run("run_tests", project, "--out", out, "--command", "true", "--audit", command)
    assert tests["result"] == "passed"
    assert (audit["what"], audit["network"], audit["result"]) == ("audit", "not blocked", "ran, read the output")
    assert Path(audit["output"]).read_text() == "GHSA-7fh5-64p2-3v2j\n"
    run("assessment", "prepare", "--out", out)
    task = json.loads((out / "tasks" / "app.json").read_text())
    assert [item["what"] for item in task["test_runs"]] == ["tests", "audit"]
    assert conditions(out) == ["the build passes"]


@pytest.mark.parametrize(("code", "status"), [(0, "updated"), (1, "not updated")])
def test_a_fresh_database_is_downloaded_only_on_request(
    code: int, status: str, project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    log = tmp_path / "trivy.log"
    text = f'#!/bin/sh\necho "$@" >> {log}\necho no answer >&2\nexit {code}\n'
    program(tmp_path, monkeypatch, "trivy", text)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    out = planned(project, tmp_path, [])
    _, found = run("scan_repo", "analyze", "--out", out, "--offline", "--timeout", 60)
    assert "vulnerability_database" not in found and "--download-db-only" not in log.read_text()
    _, found = run("scan_repo", "analyze", "--out", out, "--offline", "--timeout", 60, "--update-database")
    assert found["vulnerability_database"]["status"] == status and "--download-db-only" in log.read_text()


def test_a_stopped_run_leaves_nothing_behind(docker: Path, project: Path, tmp_path: Path) -> None:
    out, mark = planned(project, tmp_path, []), tmp_path / "mark"
    script = [sys.executable, "-I", "-B", SKILL / "scripts" / "run_tests.py", project, "--out", out]
    process = subprocess.Popen(
        [*script, "--command", f"echo $$ > {mark}; sleep 30", "--services", services_file(tmp_path)],
        stdout=subprocess.DEVNULL,
    )
    end = time.monotonic() + 10
    while not (mark.is_file() and mark.read_text().strip()) and time.monotonic() < end:
        time.sleep(0.05)
    process.send_signal(signal.SIGTERM)
    process.wait(timeout=10)
    assert docker.read_text().splitlines()[-1].startswith("rm -f -v assess-db-")
    assert not alive(int(mark.read_text()))


def alive(process: int) -> Any:
    state = Path(f"/proc/{process}/stat")
    return state.is_file() and state.read_text().rpartition(")")[2].split()[0] != "Z"


def test_a_command_is_needed(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [])
    with pytest.raises(AssertionError, match="name a command"):
        run("run_tests", project, "--out", out)


def test_every_service_says_how_to_know_that_it_is_ready(tmp_path: Path) -> None:
    file = services_file(tmp_path)
    plan = json.loads(file.read_text())
    for ready in (None, "", " ", 0):
        plan["services"][0]["ready"] = ready
        file.write_text(json.dumps(plan))
        with pytest.raises(common.services.ServiceError, match="needs 'ready'"):
            common.services.read_services(file)


def test_a_service_that_cannot_be_asked_is_named(docker: Path, project: Path, tmp_path: Path) -> None:
    file = services_file(tmp_path)
    plan = json.loads(file.read_text())
    plan["services"][0]["ready"] = False
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        fake = docker.parent / "bin-docker" / "docker"
        fake.write_text(fake.read_text().replace("45678", str(server.getsockname()[1])))
        file.write_text(json.dumps(plan))
        out = planned(project, tmp_path, [])
        _, [record] = run("run_tests", project, "--out", out, "--command", "true", "--services", file)
    assert record["result"] == "passed" and record["ready_not_checked"] == ["db"]
    assert not [line for line in docker.read_text().splitlines() if line.startswith("exec")]


def test_a_question_without_an_end_does_not_hold_the_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    more = "exec) exec sleep 20;;"
    program(tmp_path, monkeypatch, "docker", DOCKER.format(log=tmp_path / "docker.log", more=more))
    monkeypatch.setattr(common.services, "READY_S", 0.5)
    services, _ = common.services.read_services(services_file(tmp_path))
    start = time.monotonic()
    with pytest.raises(common.services.ServiceError, match="was not ready"):
        with common.services.running(services, []):
            pass
    assert time.monotonic() - start < 5


def test_a_container_that_stays_is_named(project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    more = "rm) echo no permission >&2; exit 1;;"
    program(tmp_path, monkeypatch, "docker", DOCKER.format(log=tmp_path / "docker.log", more=more))
    out = planned(project, tmp_path, [])
    _, [record] = run("run_tests", project, "--out", out, "--command", "true", "--services", services_file(tmp_path))
    [name] = record["containers_not_removed"]
    assert record["result"] == "passed" and name.startswith("assess-db-")


def test_a_mistake_in_our_command_does_not_count_but_stays(project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [], answers("ERR"))
    run("run_tests", project, "--out", out, "--build", "true", "--command", "flase")
    run("run_tests", project, "--out", out, "--command", "true")
    assert conditions(out) == ["the tests pass"], "a failure does not go away by itself"
    run("run_tests", project, "--out", out, "--command", "true", "--instead-of", "flase")
    assert conditions(out) == []
    [old] = [item for item in json.loads((out / "tests.json").read_text()) if item["command"] == "flase"]
    assert (old["result"], old["replaced_by"]) == ("failed", "true")
    with pytest.raises(AssertionError, match="no such command"):
        run("run_tests", project, "--out", out, "--command", "true", "--instead-of", "never typed")


def test_what_was_not_started_does_not_spoil_a_success(docker: Path, project: Path, tmp_path: Path) -> None:
    out = planned(project, tmp_path, [], answers("ERR"))
    file = services_file(tmp_path, "absent:1")
    run("run_tests", project, "--out", out, "--command", "make test", "--services", file)
    run("run_tests", project, "--out", out, "--command", "true", "--build", "true")
    assert conditions(out) == []


@pytest.mark.parametrize(
    "line",
    [
        "https://bob:{}@pkgs.example.com/simple",
        "https://{}@pkgs.example.com/simple",
        "//pkgs.example.com/:_authToken={}",
        "//pkgs.example.com/:_auth = {}",
        "NPM_TOKEN={}",
        "Authorization: Bearer {}",
        '{{"password": "{}"}}',
        '{{\\"password\\": \\"{}\\"}}',
    ],
)
def test_the_check_of_dependencies_shows_no_password(line: str) -> None:
    for value in ("hunter-two", "p@ss:word"):
        shown = run_tests.without_values(line.format(value), [])
        assert value not in shown and "hunter" not in shown and "word:" not in shown and "[masked]" in shown, shown


@pytest.mark.parametrize(
    "line",
    [
        "GHSA-7fh5-64p2-3v2j CVE-2024-12345 >=4.0.0 <4.17.21",
        '"jsonwebtoken": {"severity": "high", "range": "<=8.5.1"}',
        '"token": {"via": ["x"]}',
        "https://registry.example.com/@scope/name/-/name-1.0.0.tgz",
        "sha512-kAzAoXB5tgfrMTRNVHBtVNtWJaSmvVXSPxTgKxQqKoGmmXoYDK9BwNSnzKQnXhJuYLa",
    ],
)
def test_the_answer_about_dependencies_stays_readable(line: str) -> None:
    assert run_tests.without_values(line, []) == line


def test_only_the_check_of_dependencies_gets_the_proxy(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HTTPS_PROXY", "http://bob:hunter-two@proxy.example.com:3128")
    out = planned(project, tmp_path, [])
    show = 'echo "[$HTTPS_PROXY]" "${HTTPS_PROXY#http://}"'
    _, [tests, audit] = run("run_tests", project, "--out", out, "--command", show, "--audit", show)
    seen, checked = (Path(record["output"]).read_text() for record in (tests, audit))
    assert "proxy.example.com" not in seen and checked.count("proxy.example.com") == 2 and "hunter" not in checked


@pytest.mark.parametrize("no_proxy", ["", "localhost"])
def test_the_database_is_downloaded_through_the_proxy(
    no_proxy: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("https_proxy", "http://bob:hunter-two@proxy.example.com:3128")
    monkeypatch.setenv("NO_PROXY", no_proxy)
    program(tmp_path, monkeypatch, "trivy", '#!/bin/sh\necho "no route from localhost to $https_proxy" >&2\nexit 1\n')
    reason = scan.database.update_database()["reason"]
    assert reason == "no route from localhost to http://[masked]@proxy.example.com:3128"
