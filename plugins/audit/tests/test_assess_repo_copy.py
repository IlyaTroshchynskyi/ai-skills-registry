"""What gets into the copy in which an assessed project is built and tested, and what stays behind."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import run_tests
from assess_repo_helpers import KEY, commit, git, planned, run


def copied(project: Path, tmp_path: Path) -> tuple[Path, dict[str, Any]]:
    left = run_tests.copy_repository(project, tmp_path / "copy", tmp_path / "out")
    return tmp_path / "copy", left


def ignored(project: Path, *lines: str) -> None:
    (project / ".gitignore").write_text("\n".join(lines) + "\n")
    commit(project)


def written(path: Path, text: str = "x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_settings_in_a_submodule_stay_behind(project: Path, tmp_path: Path) -> None:
    library = tmp_path / "library"
    for name in ("a.py", ".env.example"):
        written(library / name)
    written(library / ".gitignore", ".env\n")
    commit(library)
    commit(project)
    git(project, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(library), "lib")
    git(project, "commit", "-qm", "library")
    written(project / "lib" / ".env", f"KEY={KEY}")
    copy, left = copied(project, tmp_path)
    assert {path.name for path in (copy / "lib").iterdir()} >= {"a.py", ".env.example"}
    assert not (copy / "lib" / ".env").exists() and left["settings_left_out"] == ["lib/.env"]


def test_a_file_that_was_moved_with_git_is_copied(project: Path, tmp_path: Path) -> None:
    commit(project)
    (project / "lib" / "deep").mkdir(parents=True)
    git(project, "mv", "app/names.py", "lib/deep/labels.py")
    copy, left = copied(project, tmp_path)
    assert (copy / "lib" / "deep" / "labels.py").is_file() and not (copy / "app" / "names.py").exists()
    assert left == {"settings_left_out": [], "new_files_left_out": []}


def test_new_files_that_git_does_not_know_are_named(project: Path, tmp_path: Path) -> None:
    ignored(project, "*.log", "node_modules/", "my-env/")
    git(project, "config", "core.excludesFile", "/dev/null")
    written(project / ".git" / "info" / "exclude", "notes.txt\n")
    for name in ("app/money.py", "new/a.py", "new/b.py", "app/x.log", "notes.txt", "app/.env", "vendor/x.php"):
        written(project / name)
    out = Path(run("scan_repo", "inventory", project)[1]["results"])
    assert out.parent == project
    _, [record] = run("run_tests", project, "--out", out, "--command", "test ! -e new && test -e vendor/x.php")
    assert record["result"] == "passed" and record["settings_left_out"] == ["app/.env"]
    assert record["new_files_left_out"] == ["app/money.py", "new/"]


@pytest.mark.parametrize(
    "name", ["env/pyvenv.cfg", "app/python/pyvenv.cfg", "obj/project.assets.json", ".yarn/cache/a.zip", ".pnp.cjs"]
)
def test_installed_packages_are_copied_whatever_their_name_is(name: str, project: Path, tmp_path: Path) -> None:
    ignored(project, "env/", "python/", "obj/", ".yarn/", ".pnp.cjs")
    beside = Path(name).parent / "lib" / "credentials.py"
    written(project / name)
    if "/" in name:
        written(project / beside, 'METHOD = "assume-role2"\n')
    copy, _ = copied(project, tmp_path)
    assert (copy / name).is_file() and ("/" not in name or (copy / beside).is_file())
    assert "assume-role2" not in run_tests.known_values(copy), "packages hold no secrets of the project"


@pytest.mark.parametrize(
    ("name", "kept"),
    [
        ("app/credentials.py", True),
        ("app/CredentialsProvider.java", True),
        ("credentials.json", False),
        ("credentials.sh", False),
        ("credentials", False),
        ("credentials.py.bak", False),
    ],
)
def test_code_that_reads_credentials_is_no_settings_file(name: str, kept: bool, project: Path, tmp_path: Path) -> None:
    written(project / name)
    copy, left = copied(project, tmp_path)
    assert (copy / name).is_file() == kept and (name in left["settings_left_out"]) != kept


def test_a_folder_that_is_not_in_the_copy_is_the_reason(project: Path, tmp_path: Path) -> None:
    commit(project)
    out = planned(project, tmp_path, [])
    written(project / "new" / "a.py")
    _, [record] = run("run_tests", project, "--out", out, "--command", "true", "--folder", "new")
    assert record["result"] == "not started" and "not in the last commit" in record["reason"]
