"""Run the installed analyzers over each repository and join their records."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from common.environment import clean_environment, network_block

from scan.model import Context, Tool
from scan.tools import TOOLS

TOOL_TIMEOUT_S = 300.0


def tool_version(tool: Tool, home: Path) -> str:
    try:
        done = subprocess.run(
            [tool.binary, *tool.version],
            capture_output=True,
            text=True,
            timeout=60,
            cwd=home,
            env=clean_environment(str(home)),
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    match = re.search(r"\d+\.\d+(\.\d+)?", done.stdout + done.stderr)
    return match.group(0) if match else "unknown"


def run_tool(tool: Tool, context: Context) -> dict[str, Any]:
    record: dict[str, Any] = {"tool": tool.name, "finds": tool.finds, "hits": []}
    targets = tool.targets(context)
    if not targets:
        return {**record, "status": "nothing to check"}
    if not shutil.which(tool.binary):
        return {
            **record,
            "status": "not installed",
            "would_check": len(targets) if targets != ["."] else len(context.entries),
        }
    home = context.home / re.sub(r"\W+", "-", tool.name)
    home.mkdir()
    own = Context(context.repo, home, context.entries, context.skipped, context.git, context.timeout, context.prefix)
    record["version"] = tool_version(tool, home)
    try:
        done = subprocess.run(
            [*context.prefix, *tool.command(own, targets)],
            capture_output=True,
            text=True,
            cwd=home,
            env={**clean_environment(str(home)), **tool.environment()},
            stdin=subprocess.DEVNULL,
            timeout=context.timeout + 30,
            errors="replace",
        )
        if done.returncode not in tool.good_codes:
            return {**record, "status": "failed", "reason": f"exit code {done.returncode}"}
        hits, notes = tool.parse(own, done.stdout)
    except subprocess.TimeoutExpired:
        return {**record, "status": "failed", "reason": f"no result in {int(context.timeout)} seconds"}
    except (OSError, ValueError, KeyError, TypeError, IndexError, StopIteration) as error:
        return {**record, "status": "failed", "reason": f"unexpected output ({type(error).__name__})"}
    known = {entry["file"] for entry in context.entries}
    inside = [item for item in hits if item["file"] in known]
    return {
        **record,
        "status": "ran",
        "checked": len(targets) if targets != ["."] else len(context.entries),
        "hits": [{"tool": tool.name, **item} for item in inside],
        "notes": notes,
    }


STATUS_ORDER = ("failed", "ran", "not installed", "nothing to check")


def one_record(records: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
    """Join the records of one tool over the repositories."""
    if len(records) == 1:
        return records[0][1]
    first = dict(min((record for _, record in records), key=lambda record: STATUS_ORDER.index(record["status"])))
    for key in ("checked", "would_check"):
        if key in first:
            first[key] = sum(record.get(key, 0) for _, record in records)
    first["notes"] = list(dict.fromkeys(note for _, record in records for note in record.get("notes", [])))
    if len({record["status"] for _, record in records}) > 1:
        first["by_repository"] = {name: record["status"] for name, record in records}
    return first


def scan(repository: dict[str, Any], inventory: dict[str, Any], timeout: float, prefix: list[str]) -> list[Any]:
    own = repository["prefix"]
    local = lambda name: name.removeprefix(own)
    entries = [{**entry, "file": local(entry["file"])} for entry in inventory["files"] if entry["file"].startswith(own)]
    skipped = [local(name) for name in inventory["skipped_folders"] if name.startswith(own)]
    with tempfile.TemporaryDirectory(prefix="assess-") as folder:
        context = Context(Path(repository["path"]), Path(folder), entries, skipped, repository["git"], timeout, prefix)
        with ThreadPoolExecutor(max_workers=4) as pool:
            return list(pool.map(lambda tool: run_tool(tool, context), TOOLS))


def analyze(inventory: dict[str, Any], timeout: float) -> dict[str, Any]:
    prefix = network_block()
    repositories = inventory["repositories"]
    runs = [scan(repository, inventory, timeout, prefix) for repository in repositories]
    hits = []
    for repository, records in zip(repositories, runs):
        for record in records:
            hits += [{**item, "file": repository["prefix"] + item["file"]} for item in record.pop("hits")]
    names = [repository["name"] for repository in repositories]
    records = [one_record(list(zip(names, same))) for same in zip(*runs)]
    counts = Counter(item["tool"] for item in hits)
    for record in records:
        if record["status"] == "ran":
            record["hits"] = counts[record["tool"]]
    return {
        "network": "blocked by the system" if prefix else "not blocked: tools ran with offline flags only",
        "tools": records,
        "hits": hits,
    }
