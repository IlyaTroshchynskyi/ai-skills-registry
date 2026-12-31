"""List the files of the last commit with their kind, language, size and signals, and sum them up."""

from __future__ import annotations

import datetime
import hashlib
import shutil
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from scan.coverage import coverage_reports
from scan.files import read_text, walk
from scan.git import committed_files, git_facts, in_last_commit
from scan.patterns import (
    AGENT_FILES,
    DOCUMENT_SUFFIXES,
    GENERATED,
    INFRA_FOLDER,
    INFRA_PATTERN,
    KUBERNETES,
    LANGUAGES,
    LOCKS,
    MANIFEST_PATTERN,
    MANIFESTS,
    MIGRATION_PATTERN,
    SIGNALS,
    SUPPRESSIONS,
    TEST_PATTERN,
    TO_REVIEWERS,
    TOOL_SETTINGS,
    TOOLCHAIN,
)
from scan.tools import TOOLS


def kind_of(name: str, text: str | None) -> str:
    base = name.rsplit("/", 1)[-1]
    suffix = Path(base).suffix.lower()
    if AGENT_FILES.search(name):
        return "agent instructions"
    if INFRA_PATTERN.search(name) or (suffix in {".yaml", ".yml"} and text and KUBERNETES.search(text)):
        return "infrastructure"
    # `web/src/components/charts/` holds screens. Programs count as infrastructure only in a folder at the top.
    program = LANGUAGES.get(suffix) not in {None, "Shell", "PowerShell", "Terraform", "Bicep"}
    in_folder = INFRA_FOLDER.match(name) if program else INFRA_FOLDER.search(name)
    if in_folder and suffix not in DOCUMENT_SUFFIXES:
        return "infrastructure"
    if base in LOCKS:
        return "lock file"
    if base in MANIFESTS or base in TOOLCHAIN or MANIFEST_PATTERN.search(name):
        return "manifest"
    if MIGRATION_PATTERN.search(name):
        return "migration"
    if TEST_PATTERN.search(name):
        return "test"
    if suffix in DOCUMENT_SUFFIXES or base.upper().startswith(("README", "LICENSE", "COPYING", "CHANGELOG")):
        return "document"
    if text is None:
        return "binary or too large"
    if LANGUAGES.get(suffix):
        return "source"
    return "other"


def digest(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def describe(repo: Path, path: Path) -> dict[str, Any]:
    name = path.relative_to(repo).as_posix()
    text = read_text(path)
    entry: dict[str, Any] = {"file": name, "kind": kind_of(name, text), "bytes": path.stat().st_size}
    entry["sha256"] = digest(path)
    language = LANGUAGES.get(path.suffix.lower())
    if language:
        entry["language"] = language
    if text is None:
        return entry
    entry["lines"] = len(text.splitlines())
    if path.name.endswith((".min.js", ".min.css")) or GENERATED.search("\n".join(text.splitlines()[:5])):
        entry["generated"] = True
    if entry["kind"] in {"source", "migration", "test"}:
        entry["signals"] = [label for label, pattern in SIGNALS.items() if pattern.search(text)]
    marks = len(SUPPRESSIONS.findall(text))
    if marks:
        entry["suppressions"] = marks
    addressed = [number for number, line in enumerate(text.splitlines(), 1) if TO_REVIEWERS.search(line)]
    if addressed:
        entry["addresses_reviewers"] = addressed
    return entry


def named_repositories(paths: list[Path]) -> list[dict[str, Any]]:
    """Give every repository a name. File names carry it as a prefix only when there are several repositories."""
    for one in paths:
        for two in paths:
            if one is not two and (one == two or one in two.parents):
                raise SystemExit(f"{two} is named twice or lies inside {one}")
    named: list[dict[str, Any]] = []
    for path in paths:
        name, number = path.name, 2
        while name in {item["name"] for item in named}:
            name, number = f"{path.name}-{number}", number + 1
        named.append({"name": name, "path": str(path), "prefix": f"{name}/" if len(paths) > 1 else ""})
    return named


def build_inventory(repositories: list[dict[str, Any]], out: Path) -> dict[str, Any]:
    files: list[dict[str, Any]] = []
    outside: list[dict[str, Any]] = []
    skipped: list[str] = []
    left_with_files: dict[str, int] = {}
    described = []
    for item in repositories:
        repo, prefix = Path(item["path"]), item["prefix"]
        git = git_facts(repo)
        committed = in_last_commit(repo, git)
        names = committed_files(repo, git)
        paths, left = walk(repo, out, {folder.as_posix() for name in names for folder in Path(name).parents})
        for folder in left:
            count = sum(name.startswith(folder) for name in names)
            if count:
                left_with_files[prefix + folder] = count
        everything_here = {path: path.relative_to(repo).as_posix() for path in paths}
        paths = [path for path, name in everything_here.items() if committed(name)]
        others = [path for path, name in everything_here.items() if not committed(name)]
        with ThreadPoolExecutor() as pool:
            entries = list(pool.map(lambda path, root=repo: describe(root, path), paths))
        files += [{**entry, "file": prefix + entry["file"]} for entry in entries]
        skipped += [prefix + name for name in left]
        reports = [prefix + path.relative_to(repo).as_posix() for path in coverage_reports(repo)]
        outside += [{"file": prefix + everything_here[path], "sha256": digest(path)} for path in others]
        described.append({**item, "git": git, "not_in_last_commit": len(others), "coverage_reports": reports})
    return {
        "repositories": described,
        "made_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "skipped_folders": skipped,
        "committed_but_skipped": left_with_files,
        "not_in_last_commit": outside,
        "files": files,
    }


def summary(inventory: dict[str, Any]) -> dict[str, Any]:
    entries = inventory["files"]
    named = lambda kind: [entry["file"] for entry in entries if entry["kind"] == kind]
    lines: Counter[str] = Counter()
    folders: Counter[str] = Counter()
    for entry in entries:
        if entry.get("language") and not entry.get("generated"):
            lines[entry["language"]] += entry.get("lines", 0)
        if entry["kind"] in {"source", "migration"}:
            folders["/".join(entry["file"].split("/")[:-1]) + "/"] += entry.get("lines", 0)
    return {
        "repositories": inventory["repositories"],
        "files": len(entries),
        "lines_by_language": dict(lines.most_common()),
        "source_lines_by_folder": dict(sorted(folders.items())),
        "manifests": named("manifest"),
        "lock_files": named("lock file"),
        "infrastructure": named("infrastructure"),
        "migrations": named("migration"),
        "test_lines_by_folder": test_lines(entries),
        "documents": named("document"),
        "agent_instructions": named("agent instructions"),
        "language_model": [
            entry["file"]
            for entry in entries
            if entry["kind"] == "source" and "language model" in entry.get("signals", [])
        ],
        "generated": [entry["file"] for entry in entries if entry.get("generated")],
        "not_read_as_text": named("binary or too large"),
        "text_that_addresses_reviewers": [
            f"{entry['file']}:{number}" for entry in entries for number in entry.get("addresses_reviewers", [])
        ],
        "suppressions": {entry["file"]: entry["suppressions"] for entry in entries if entry.get("suppressions")},
        "settings_of_analyzers": [entry["file"] for entry in entries if TOOL_SETTINGS.search(entry["file"])],
        "skipped_folders": inventory["skipped_folders"],
        "committed_but_skipped": inventory["committed_but_skipped"],
        "tools": {tool.name: shutil.which(tool.binary) or "not installed" for tool in TOOLS},
    }


def test_lines(entries: list[dict[str, Any]]) -> dict[str, int]:
    folders: Counter[str] = Counter()
    for entry in entries:
        if entry["kind"] == "test":
            folders["/".join(entry["file"].split("/")[:-1][:3]) + "/"] += entry.get("lines", 0)
    return dict(sorted(folders.items()))
