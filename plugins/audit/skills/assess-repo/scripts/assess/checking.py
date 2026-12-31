"""Check the results of the agents: their format, their quotes, and which mandatory files they really opened."""

from __future__ import annotations

import json
import os
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path

from common.results import read_json

from assess.answers import read_result
from assess.constants import FIRST_PAGE_BYTES, Json
from assess.masking import mask_secrets
from assess.parts import Files, expected_signs, files_of, folder_of, parts_of, with_bugs
from assess.review import covering
from assess.strengths import praise_errors
from assess.validation import finding_errors, is_bad, rewrite_errors, sign_errors


def transcripts(session: str | None) -> Iterator[Path]:
    if not session:
        return
    homes = [Path(os.environ["CLAUDE_CONFIG_DIR"])] if os.environ.get("CLAUDE_CONFIG_DIR") else []
    for home in [*homes, Path.home() / ".claude"]:
        yield from home.glob(f"projects/*/{session}/subagents/**/*.jsonl")


def opened_files(transcript: Path, files: Files) -> tuple[set[str], dict[str, list[tuple[int, int | None]]]]:
    tasks: set[str] = set()
    calls: dict[str, tuple[str, int, int | None]] = {}
    failed: set[str] = set()
    for line in transcript.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            content = json.loads(line).get("message", {}).get("content")
        except (ValueError, AttributeError):
            continue
        for block in content if isinstance(content, list) else []:
            if block.get("type") == "tool_result" and block.get("is_error"):
                failed.add(block.get("tool_use_id"))
            if block.get("type") != "tool_use" or block.get("name") != "Read":
                continue
            asked = block["input"]
            path = Path(str(asked.get("file_path")))
            name = files.name(path)
            if path.parent.name == "tasks" and path.suffix == ".json":
                tasks.add(path.stem)
            elif name:
                start = int(asked.get("offset") or 1)
                end = start + int(asked["limit"]) - 1 if asked.get("limit") else None
                calls[block["id"]] = (name, start, end)
    opened: dict[str, list[tuple[int, int | None]]] = {}
    for key, (name, start, end) in calls.items():
        if key not in failed:
            opened.setdefault(name, []).append((start, end))
    return tasks, opened


def read_whole(entry: Json, spans: list[tuple[int, int | None]]) -> bool:
    lines = entry.get("lines") or 0
    if any(start <= 1 and end is None for start, end in spans):
        return entry["bytes"] <= FIRST_PAGE_BYTES or len(spans) > 1
    reached = 0
    for start, end in sorted(spans, key=lambda span: span[0]):
        if start > reached + 1:
            return False
        reached = max(reached, end if end is not None else lines)
    return reached >= lines


def by_folder(names: list[str], opened: Iterable[str]) -> dict[str, str]:
    """Count unopened files for each folder: a list of names would fill the report."""
    seen = set(opened)
    totals: Counter[str] = Counter()
    left: Counter[str] = Counter()
    for name in names:
        folder = folder_of(name)
        totals[folder] += 1
        left[folder] += name not in seen
    return {folder: f"{left[folder]} of {total}" for folder, total in sorted(totals.items()) if left[folder]}


def coverage(out: Path, plan: Json, session: str | None) -> Json:
    files = files_of(out)
    logs: dict[str, dict[str, list[tuple[int, int | None]]]] = {}
    for transcript in transcripts(session):
        tasks, opened = opened_files(transcript, files)
        for name in tasks:
            for file, spans in opened.items():
                logs.setdefault(name, {}).setdefault(file, []).extend(spans)
    result: Json = {}
    lists = read_json(out / "tasks" / "files.json")
    for part in with_bugs(out, plan):
        searched = lists.get(part["id"]) or {}
        task = read_json(out / "tasks" / f"{part['id']}.json")
        wanted = [item["file"] for item in task["must_read"]]
        opened = logs.get(part["id"])
        report = {"source": "log of tool calls", "must_read": len(wanted)}
        if opened is None:
            claimed = set((read_result(out, part["id"]) or {}).get("files_read") or [])
            opened = {name: [(1, None)] for name in claimed if name in files.entries}
            report["source"] = "the agent's own list, not checked"
        whole = {
            name for name, spans in opened.items() if name in files.entries and read_whole(files.entries[name], spans)
        }
        report["opened"] = len(opened)
        report["not_opened"] = [name for name in wanted if name not in opened]
        report["opened_in_part"] = [name for name in wanted if name in opened and name not in whole]
        report["other_files_not_opened"] = by_folder(searched.get("other_files") or [], opened)
        report["tests_not_opened"] = by_folder(searched.get("tests") or [], opened)
        result[part["id"]] = report
    return result


def check(out: Path, session: str | None) -> Json:
    plan, files = read_json(out / "plan.json"), files_of(out)
    parts = with_bugs(out, plan)
    ids = {part["id"] for part in parts_of(plan)}
    covered = coverage(out, plan, session)
    report: Json = {}
    seen: set[str] = set()
    for part in parts:
        result = read_result(out, part["id"])
        if result is None:
            report[part["id"]] = {"errors": ["no result, or it is not valid JSON"]}
            continue
        errors = sign_errors(files, part, result, ids - {part["id"]}) + rewrite_errors(result) + praise_errors(files, result)
        known = set(expected_signs(part))
        for finding in result.get("findings") or []:
            errors += [f"{finding.get('id')}: {text}" for text in finding_errors(files, part, finding, known, ids)]
            if finding.get("id") in seen:
                errors.append(f"{finding['id']}: this id is used twice")
            seen.add(finding.get("id"))
        report[part["id"]] = {
            "errors": errors,
            "not_opened": covered[part["id"]]["not_opened"],
            "opened_in_part": covered[part["id"]]["opened_in_part"],
            "coverage_from": covered[part["id"]]["source"],
        }
    results = {part["id"]: read_result(out, part["id"]) or {} for part in parts}
    handed: dict[tuple[str, ...], Json] = {}
    for name, result in results.items():
        for sign, item in (result.get("signs") or {}).items():
            if not item.get("owner") or not is_bad(sign, item.get("answer")):
                continue
            behind = covering(sign, item, (results.get(item["owner"]) or {}).get("findings") or [])
            closest = [{"id": finding.get("id"), "claim": finding.get("claim")} for finding in behind]
            row = {"from": name, "to": item["owner"], "signs": [], "closest": closest}
            row |= {"note": item.get("note"), "evidence": item.get("evidence")}
            key = (name, item["owner"], *(str(one["id"]) for one in closest or [{"id": sign}]))
            handed.setdefault(key, row)["signs"].append(sign)
    return {"parts": report, "handed_over": list(handed.values()), "masked_in_files": mask_secrets(out, files)}
