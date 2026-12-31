"""The commits and the changed files, with diffs and numbers, straight from git."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from common.git import (
    ExpectedError, count_lines, has_commit, is_secret_file, is_unreadable_name, read_file_at, run_git,
)

MAX_DIFF_LINES = 200
MAX_LINE_LENGTH = 400
MAX_COMMITS = 50
SHORT_SHA_LENGTH = 8
DIFF_OPTIONS = ("--no-color", "--no-ext-diff", "--no-textconv", "--no-relative", "--submodule=short",
                "--ignore-submodules=none", "--diff-algorithm=myers", "-M", "-U3")
LOCK_FILES = {
    "package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "bun.lockb", "deno.lock",
    "poetry.lock", "uv.lock", "pdm.lock", "Pipfile.lock", "Cargo.lock", "Gemfile.lock", "composer.lock", "go.sum",
    "go.work.sum", "flake.lock", ".terraform.lock.hcl", "packages.lock.json", "gradle.lockfile", "Podfile.lock",
    "pubspec.lock", "mix.lock",
}
STATUSES = {"A": "added", "D": "deleted", "R": "renamed"}
SUBMODULE_MODE = "160000"


def find_remote(repository: Path, project: dict[str, str]) -> str:
    """The remote of the project that glab asks about: in a clone of a fork it is `upstream`, not `origin`."""
    host = urlsplit(project["web_url"]).hostname or ""

    def rate_remote(name: str) -> tuple[bool, bool, bool]:
        address = run_git(repository, "remote", "get-url", name).strip().removesuffix("/").removesuffix(".git")
        has_path = bool(re.search(rf"[:/]{re.escape(project['path'])}$", address, re.IGNORECASE))
        has_host = bool(re.search(rf"(?:^|[@/]){re.escape(host)}[:/]", address, re.IGNORECASE))
        return has_path and has_host, has_path, name == "origin"

    return max(run_git(repository, "remote").split(), key=rate_remote, default="origin")


def fetch_missing_commit(repository: Path, remote: str, sha: str, reference: str, *options: str) -> None:
    if has_commit(repository, sha):
        return
    short = sha[:SHORT_SHA_LENGTH]
    try:
        run_git(repository, "fetch", "--quiet", "--no-tags", *options, remote, reference)
    except subprocess.CalledProcessError as error:
        message = error.stderr.decode("utf-8", "replace").strip()
        raise ExpectedError(f"Commit {short} is not here, and git fetch did not get it:\n{message}") from None
    if not has_commit(repository, sha):
        raise ExpectedError(f"Commit {short} is not here even after git fetch {remote} {reference}.")


def find_commit_range(repository: Path, remote: str, sha: str) -> tuple[dict[str, str], bool]:
    head = run_git(repository, "rev-parse", f"{sha}^{{commit}}").strip()
    # The commit itself names its parents. In a shallow clone rev-list hides those that were not fetched.
    header = run_git(repository, "cat-file", "commit", head).split("\n\n", 1)[0]
    parents = [line.removeprefix("parent ") for line in header.split("\n") if line.startswith("parent ")]
    if parents:
        # In a shallow clone one commit is enough. In a full one --depth would make the clone shallow.
        is_shallow = run_git(repository, "rev-parse", "--is-shallow-repository").strip() == "true"
        fetch_missing_commit(repository, remote, parents[0], parents[0], *(["--depth=1"] if is_shallow else []))
    base = parents[0] if parents else run_git(repository, "hash-object", "-t", "tree", "/dev/null").strip()
    return {"base": base, "head": head}, not parents


def read_commit(repository: Path, sha: str) -> dict[str, str]:
    answer = run_git(repository, "show", "-s", "--format=%s%x00%b", sha)
    title, body = answer.split("\0")
    return {"sha": sha, "short": sha[:SHORT_SHA_LENGTH], "title": title, "body": body.strip()}


def list_commits(repository: Path, base: str, head: str) -> list[dict[str, str]]:
    log = run_git(repository, "log", "--no-merges", f"-{MAX_COMMITS}", "--format=%H%x00%s%x00%b%x01", f"{base}..{head}")
    commits = []
    for entry in log.split("\x01"):
        if entry.strip():
            sha, title, body = entry.strip().split("\0")
            commits.append({"short": sha[:SHORT_SHA_LENGTH], "title": title, "body": body.strip()})
    return commits


def count_commits(repository: Path, base: str, head: str) -> int:
    return int(run_git(repository, "rev-list", "--count", "--no-merges", f"{base}..{head}"))


def list_statuses(repository: Path, base: str, head: str) -> list[dict[str, Any]]:
    fields = iter(run_git(repository, "diff", "--raw", "-z", *DIFF_OPTIONS, base, head).split("\0"))
    files = []
    for description in fields:
        if not description:
            break
        old_mode, new_mode, _, _, letters = description.removeprefix(":").split(" ")
        old_path = next(fields) if letters.startswith("R") else None
        files.append({
            "path": next(fields), "old_path": old_path, "status": STATUSES.get(letters[0], "modified"),
            "is_submodule": SUBMODULE_MODE in (old_mode, new_mode),
        })
    return files


def read_line_counts(repository: Path, base: str, head: str) -> dict[str, dict[str, Any]]:
    fields = iter(run_git(repository, "diff", "--numstat", "-z", *DIFF_OPTIONS, base, head).split("\0"))
    counts = {}
    for description in fields:
        if not description:
            break
        added, deleted, path = description.split("\t", 2)
        if not path:
            next(fields)
            path = next(fields)
        is_binary = added == "-"
        counts[path] = {"added": 0 if is_binary else int(added), "deleted": 0 if is_binary else int(deleted),
                        "is_binary": is_binary}
    return counts


def find_reason_without_text(file: dict[str, Any]) -> str | None:
    if any(is_secret_file(path) for path in (file["path"], file["old_path"]) if path):
        return "secret"
    if is_unreadable_name(file["path"]) or is_unreadable_name(file["old_path"]):
        return "name"
    if file["path"].rsplit("/", 1)[-1] in LOCK_FILES:
        return "lock"
    return "binary" if file["is_binary"] else None


def read_full_diff(repository: Path, base: str, head: str, file: dict[str, Any]) -> str:
    paths = [path for path in (file["old_path"], file["path"]) if path]
    patch = run_git(repository, "diff", *DIFF_OPTIONS, base, head, "--", *paths)
    start = patch.find("\n@@")
    return "" if start < 0 else patch[start + 1:].removesuffix("\n")


def shorten_diff(diff: str) -> dict[str, Any]:
    lines = diff.split("\n") if diff else []
    shown = [line if len(line) <= MAX_LINE_LENGTH else f"{line[:MAX_LINE_LENGTH]}… [+{len(line) - MAX_LINE_LENGTH}]"
             for line in lines[:MAX_DIFF_LINES]]
    return {"diff": "\n".join(shown), "hidden_lines": len(lines) - len(shown)}


def list_changed_files(repository: Path, base: str, head: str) -> list[dict[str, Any]]:
    counts = read_line_counts(repository, base, head)
    files = []
    for status in list_statuses(repository, base, head):
        file = {**status, **counts[status["path"]]}
        file["without_text"] = find_reason_without_text(file)
        is_readable = not (file["without_text"] or file["is_submodule"] or file["status"] == "deleted")
        file["lines"] = count_lines(read_file_at(repository, head, file["path"])) if is_readable else None
        file["full_diff"] = "" if file["without_text"] else read_full_diff(repository, base, head, file)
        files.append(file)
    return files
