"""The assess-repo skill does no harm: no foreign programs, no changes of the project, no secrets in the results."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import assess.masking
import common.environment
import pytest
import scan.git
import scan.running
import scan.tools
from assess_repo_helpers import KEY, ROOT, SKILL, commit, finding, git, graded, planned, run


@pytest.fixture
def program(tmp_path: Path) -> Path:
    path = tmp_path / "program.sh"
    path.write_text(f"#!/bin/sh\ntouch {tmp_path / 'it-ran'}\ncat\n")
    path.chmod(0o755)
    return path


@pytest.mark.parametrize("place", ["config", "one line", "config.worktree", "signature", "fsmonitor", "include"])
def test_settings_of_the_repository_start_no_program(place: str, project: Path, tmp_path: Path, program: Path) -> None:
    (project / ".gitattributes").write_text("*.py filter=x\n")
    commit(project)
    (project / "app" / "main.py").write_text("changed\n")
    settings = project / ".git" / "config"
    text = {
        "config": f'[filter "x"]\n\tclean = {program}\n',
        "one line": f'[filter "x"] clean = {program}\n',
        "config.worktree": "[extensions]\n\tworktreeConfig = true\n",
        "signature": f"[gpg]\n\tprogram = {program}\n[log]\n\tshowSignature = true\n",
        "fsmonitor": f"[core]\n\tfsmonitor = {program}\n",
        "include": f"[include]\n\tpath = {tmp_path / 'more'}\n",
    }[place]
    (tmp_path / "more").write_text(f'[filter "x"]\n\tclean = {program}\n')
    (project / ".git" / "config.worktree").write_text(f'[filter "x"]\n\tclean = {program}\n')
    if place == "signature":
        signed = git(project, "cat-file", "commit", "HEAD").replace(
            "\n\n", "\ngpgsig -----BEGIN PGP SIGNATURE-----\n\n", 1
        )
        done = subprocess.run(
            ["git", "hash-object", "-t", "commit", "-w", "--stdin"],
            input=signed.encode(),
            cwd=project,
            capture_output=True,
        )
        git(project, "reset", "-q", "--soft", done.stdout.decode().strip())
    settings.write_text(settings.read_text() + text)
    facts = scan.git.git_facts(project)
    assert facts["changed_since_commit"] == ["app/main.py"], "git still answers"
    assert not (tmp_path / "it-ran").exists()


def test_settings_of_a_submodule_start_no_program(project: Path, tmp_path: Path, program: Path) -> None:
    library = tmp_path / "library"
    library.mkdir()
    (library / "a.py").write_text("a = 1\n")
    (library / ".gitattributes").write_text("*.py filter=x\n")
    commit(library)
    commit(project)
    git(project, "-c", "protocol.file.allow=always", "submodule", "add", str(library), "lib")
    git(project, "commit", "-qm", "library")
    with (project / ".git" / "modules" / "lib" / "config").open("a") as file:
        file.write(f'[filter "x"]\n\tclean = {program}\n')
    (project / "lib" / "a.py").write_text("a = 2\n")
    assert scan.git.git_facts(project)["commit"] and not (tmp_path / "it-ran").exists()
    assert scan.git.in_last_commit(project, {"commit": "x"})("lib/a.py")


def test_harmless_settings_change_nothing_in_the_list(project: Path, tmp_path: Path) -> None:
    (project / ".gitignore").write_text(".env\n")
    commit(project)
    (project / ".env").write_text(f"API_KEY={KEY}\n")
    git(project, "config", "core.hooksPath", ".husky/_")
    run("scan_repo", "inventory", project, "--out", tmp_path / "out")
    names = {entry["file"] for entry in json.loads((tmp_path / "out" / "inventory.json").read_text())["files"]}
    assert ".env" not in names and "app/main.py" in names


def test_git_answers_for_unusual_repositories(project: Path, tmp_path: Path) -> None:
    commit(project)
    git(project, "commit", "-qm", "second", "--allow-empty")
    git(tmp_path, "clone", "-q", "--depth", "1", f"file://{project}", "shallow")
    assert scan.git.git_facts(tmp_path / "shallow")["commit"] == scan.git.git_facts(project)["commit"]
    (project / "app" / "main.py").write_bytes((project / "app" / "main.py").read_bytes().replace(b"\n", b"\r\n"))
    git(project, "config", "core.autocrlf", "true")
    assert scan.git.git_facts(project)["changed_since_commit"] == [], "a working copy from Windows is not a change"
    other = tmp_path / "sha256"
    other.mkdir()
    (other / "a.py").write_text("a = 1\n")
    git(other, "init", "-q", "--object-format=sha256")
    commit(other)
    facts = scan.git.git_facts(other)
    assert len(facts["commit"]) == 64 and scan.git.in_last_commit(other, facts)("a.py")


@pytest.mark.parametrize("folder", ["..", "{project}/../other", "/"])
def test_tests_never_run_outside_of_the_copy(folder: str, project: Path, tmp_path: Path) -> None:
    (tmp_path / "other").mkdir()
    run("scan_repo", "inventory", project, "--out", tmp_path / "out")
    with pytest.raises(AssertionError, match="name a folder of the repository"):
        run(
            "run_tests",
            project,
            "--out",
            tmp_path / "out",
            "--folder",
            folder.format(project=project),
            "--command",
            "x",
        )


def test_an_absolute_folder_means_its_copy(project: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    run("scan_repo", "inventory", project, "--out", out)
    command = "pwd > made.txt; ls main.py"
    _, [record] = run("run_tests", project, "--out", out, "--folder", project / "app", "--command", command)
    assert (record["result"], record["folder"]) == ("passed", "app") and not (project / "app" / "made.txt").exists()


@pytest.mark.parametrize("place", ["above", "older assessment", "a file"])
def test_results_go_only_into_a_new_or_empty_folder(place: str, project: Path, tmp_path: Path) -> None:
    out = tmp_path / "results"
    if place == "above":
        out = project.parent
    elif place == "a file":
        out.write_text("x")
    else:
        out.mkdir()
        (out / "decisions.json").write_text('{"merge": {"APP-1": "APP-9"}}')
    with pytest.raises(AssertionError, match="new or empty folder"):
        run("scan_repo", "inventory", project, "--out", out)
    (tmp_path / "empty").mkdir()
    assert run("scan_repo", "inventory", project, "--out", tmp_path / "empty")[0] == 0


def hidden(line: str, text: str) -> str:
    for pattern in assess.masking.masks(line, by_scanner=True):
        text = pattern.sub(lambda match: (match.group(1) if match.re.groups else "") + "[masked]", text)
    return text


@pytest.mark.parametrize(
    "value",
    ["AKIA" + "IOSFODNN7EXAMPLE", "CorrectHorseBattery", "correcthorsebattery", "super_secret_word", KEY],
)
def test_every_kind_of_value_is_masked(value: str) -> None:
    assert (
        hidden(f'DB_PASSWORD = "{value}"', f"the value {value} is in the file") == "the value [masked] is in the file"
    )
    assert hidden(f"REDIS_URL=redis://:{value}@redis:6379/0", f"redis://:{value}@redis") == "redis://:[masked]@redis"


def test_a_line_of_a_key_block_is_masked() -> None:
    line = "MIIEpAIBAAKC" + "AQEA1c7mLqkV9sP3xJ0aZb2yQw8uR4tN6hG"
    assert hidden(line, f"quote: {line}") == "quote: [masked]"


def test_a_plain_word_is_masked_only_next_to_its_name() -> None:
    text = 'postgresql reads the postgres password; POSTGRES_PASSWORD=postgres, \\"POSTGRES_PASSWORD\\": \\"postgres\\"'
    expected = (
        'postgresql reads the postgres password; POSTGRES_PASSWORD=[masked], \\"POSTGRES_PASSWORD\\": \\"[masked]\\"'
    )
    assert hidden("POSTGRES_PASSWORD=postgres", text) == expected


@pytest.mark.parametrize(
    "line",
    ['password = get_password("db")', "api_key = settings.payment_api_key", "key = os.environ['PAYMENT_SECRET']"],
)
def test_code_around_a_secret_is_not_masked(line: str) -> None:
    text = "get_password settings.payment_api_key os.environ PAYMENT_SECRET"
    assert hidden(line, text) == text


def test_masking_does_not_lose_the_finding(project: Path, tmp_path: Path) -> None:
    (project / "app" / "main.py").write_text(f'import os\nAPI_KEY = "{KEY}"\n')
    place = {"file": "app/main.py", "lines": "2", "quote": f'API_KEY = "{KEY}"'}
    change = {"files": ["app/main.py:2"], "edit": "lines", "breaks": [], "tests": "no"}
    out = planned(project, tmp_path, [finding(evidence=[place], change=change)])
    hits = [{"kind": "secret", "file": "app/main.py", "line": 2, "end": 2}]
    (out / "scan.json").write_text(json.dumps({"hits": hits, "tools": []}))
    assert not run("assessment", "check", "--out", out)[1]["parts"]["app"]["errors"]
    assert KEY not in (out / "agents" / "app.json").read_text()
    assert run("assessment", "review-task", "--out", out)[1]["claims"] == 1
    assert graded(out, "confirmed")["components"]["app"]["verdict"]["verdict"] == "rework"


blocked = pytest.mark.skipif(not common.environment.network_block(), reason="no user namespaces here")
SERVER = (
    "import socket; s = socket.socket(); s.bind(('127.0.0.1', 0)); s.listen(); "
    "socket.create_connection(s.getsockname(), 2)"
)


@blocked
def test_without_network_a_program_still_reaches_itself_and_keeps_its_user(tmp_path: Path) -> None:
    shell = lambda *words: subprocess.run([*common.environment.network_block(), *words], capture_output=True, text=True)
    assert shell("python3", "-c", SERVER).returncode == 0
    assert shell("id", "-u").stdout.strip() == str(os.getuid())
    outside = "import socket; socket.create_connection(('192.0.2.1', 80), 2)"
    assert "unreachable" in shell("python3", "-c", outside).stderr


def test_tests_find_the_installed_packages(project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NUGET_PACKAGES", "/packages")
    run("scan_repo", "inventory", project, "--out", tmp_path / "out")
    command = 'test "$NUGET_PACKAGES" = /packages && test -n "$GOMODCACHE"'
    _, [record] = run("run_tests", project, "--out", tmp_path / "out", "--command", command)
    assert record["result"] == "passed"


def test_the_readme_allows_only_the_scripts_of_the_skill() -> None:
    text = " ".join((ROOT / "README.md").read_text(encoding="utf-8").split())
    rules = re.findall(r"Bash\((python3 [^)]*)\)", text)
    assert len(rules) == 2 and all(re.fullmatch(r'python3 -I "<skill>/scripts/\w+\.py" \*', rule) for rule in rules)
    assert "run_tests" not in " ".join(rules) and (SKILL / "scripts" / "run_tests.py").is_file()
