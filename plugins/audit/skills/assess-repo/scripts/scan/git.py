"""Ask git about the last commit only, without the settings of the repository: those can start programs."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from common.environment import clean_environment

# The settings that change what the commit means for the files on the disk. None of them can start a program.
HARMLESS = {
    "core.autocrlf": {"true", "false", "input"},
    "core.eol": {"lf", "crlf", "native"},
    "core.ignorecase": {"true", "false"},
    "extensions.objectformat": {"sha1", "sha256"},
}


def harmless_settings(repo: Path, empty: Path) -> dict[str, str]:
    """Read single values from the settings of the repository as text. Git runs in an empty folder, outside of it."""
    found = {}
    for name, allowed in HARMLESS.items():
        command = ["git", "config", "--file", str(repo / ".git" / "config"), "--no-includes", "--get", name]
        done = subprocess.run(command, capture_output=True, text=True, cwd=empty, env=environment(), timeout=60)
        value = done.stdout.strip().lower()
        if value in allowed:
            found[name] = value
    return found


def environment() -> dict[str, str]:
    return {
        **clean_environment(os.devnull),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_SYSTEM": os.devnull,
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_NO_LAZY_FETCH": "1",
    }


@contextmanager
def own_git_folder(repo: Path) -> Iterator[Path]:
    """Lend git the commits of the repository, but not its settings: filters, hooks and others start programs."""
    with tempfile.TemporaryDirectory(prefix="assess-git-") as folder:
        own, theirs = Path(folder), repo / ".git"
        kept = harmless_settings(repo, own)
        for path in (
            *(theirs / name for name in ("HEAD", "index", "packed-refs", "shallow")),
            *theirs.glob("sharedindex.*"),
        ):
            if path.is_file():
                shutil.copyfile(path, own / path.name)
        if (theirs / "info" / "exclude").is_file():
            (own / "info").mkdir()
            shutil.copyfile(theirs / "info" / "exclude", own / "info" / "exclude")
        (own / "refs").symlink_to(theirs / "refs")
        (own / "objects").mkdir()
        lines = [f"[core]\n\trepositoryformatversion = {int('extensions.objectformat' in kept)}\n\tfilemode = false\n"]
        lines += ["[{}]\n\t{} = {}\n".format(*name.split("."), value) for name, value in kept.items()]
        (own / "config").write_text("".join(lines), encoding="utf-8")
        yield own


def ask_git(repo: Path, *arguments: str) -> str:
    command = ["git", "--no-pager", "-c", "core.fsmonitor=false", "-c", f"core.hooksPath={os.devnull}"]
    with own_git_folder(repo) as own:
        theirs = {"GIT_WORK_TREE": str(repo), "GIT_OBJECT_DIRECTORY": str(repo / ".git" / "objects")}
        done = subprocess.run(
            [*command, "-C", str(repo), *arguments],
            capture_output=True,
            env={**environment(), **theirs, "GIT_DIR": str(own)},
            timeout=60,
        )
    return done.stdout.decode("utf-8", errors="replace").strip("\n") if done.returncode == 0 else ""


def git_facts(repo: Path) -> dict[str, Any]:
    """Describe the last commit, or say why it is unknown. Nothing in the skill looks at earlier commits."""
    all_files = "so all files in the folder were taken"
    if not (repo / ".git").exists():
        return {"note": f"there is no .git here, {all_files}"}
    if not (repo / ".git").is_dir():
        return {"note": f".git is a file (worktree or submodule), {all_files}"}
    if not shutil.which("git"):
        return {"note": f"git is not installed, {all_files}"}
    commit = ask_git(repo, "rev-parse", "--verify", "HEAD")
    if not commit:
        return {"note": f"git gave no commit, {all_files}"}
    # A submodule has settings of its own, and `git diff` would follow them.
    options = ("--no-ext-diff", "--no-textconv", "--ignore-submodules=all", "--name-only", "-z")
    changed = ask_git(repo, "diff", *options, "HEAD").split("\0")
    return {
        "commit": commit,
        "date": ask_git(repo, "log", "-1", "--format=%cs"),
        "changed_since_commit": [name for name in changed if name],
    }


def rows_of_commit(repo: Path) -> Iterator[tuple[str, str]]:
    """Return the kind and the name of everything in the last commit: `blob` for a file, `commit` for a submodule."""
    for row in ask_git(repo, "ls-tree", "-r", "-z", "HEAD").split("\0"):
        about, _, name = row.partition("\t")
        if name:
            yield about.split()[1], name


def committed_files(repo: Path, git: dict[str, Any]) -> set[str]:
    return {name for kind, name in rows_of_commit(repo) if kind != "commit"} if "commit" in git else set()


def staged_files(repo: Path, git: dict[str, Any]) -> set[str]:
    """Return new files that git already knows, for example after `git add` or `git mv`."""
    if "commit" not in git:
        return set()
    known = set(filter(None, ask_git(repo, "ls-files", "--cached", "-z").split("\0")))
    return known - {name for _, name in rows_of_commit(repo)}


def unknown_files(repo: Path, git: dict[str, Any]) -> list[str]:
    """Return new files that git neither knows nor ignores. A folder with nothing else in it is one entry."""
    if "commit" not in git:
        return []
    options = ("--others", "--exclude-standard", "--directory", "--no-empty-directory", "-z")
    return sorted(filter(None, ask_git(repo, "ls-files", *options).split("\0")))


def folder_in_last_commit(repo: Path, git: dict[str, Any]) -> Callable[[str], bool]:
    """Tell whether a folder holds a file of the last commit, or lies in a submodule."""
    if "commit" not in git:
        return lambda name: True
    rows = list(rows_of_commit(repo))
    folders = {str(parent) for _, name in rows for parent in Path(name).parents}
    modules = tuple(f"{name}/" for kind, name in rows if kind == "commit")
    return lambda name: name in folders or f"{name}/".startswith(modules)


def in_last_commit(repo: Path, git: dict[str, Any]) -> Callable[[str], bool]:
    """Tell whether a file belongs to the last commit. Files of a submodule count: the commit names the submodule."""
    if "commit" not in git:
        return lambda name: True
    rows = list(rows_of_commit(repo))
    names = {name for kind, name in rows if kind != "commit"}
    modules = tuple(f"{name}/" for kind, name in rows if kind == "commit")
    return lambda name: name in names or name.startswith(modules)
