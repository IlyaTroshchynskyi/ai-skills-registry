"""Find reports of coverage and match the files they count to the files of the inventory."""

from __future__ import annotations

import datetime
import json
import os
import re
import shutil
from collections import defaultdict
from pathlib import Path
from typing import Any

from common.results import COVERAGE_REPORTS, TEST_RUN_FOLDER

from scan.files import is_other_checkout, is_skipped
from scan.patterns import MAY_HOLD_COVERAGE

# A report has an entry for every line of code, so it is far larger than a source file may be.
REPORT_LIMIT = 100_000_000


def coverage_reports(folder: Path) -> list[Path]:
    """Find ready-made reports of test coverage: one for each folder, the easiest format to read first."""
    found = []
    for current, folders, names in os.walk(folder, followlinks=False):
        folders[:] = sorted(
            name
            for name in folders
            if (name in MAY_HOLD_COVERAGE or not is_skipped(name)) and not is_other_checkout(Path(current) / name)
        )
        reports = sorted((name for name in names if COVERAGE_REPORTS.match(name)), key=lambda name: name[-4:] != "json")
        found += [Path(current) / name for name in reports[:1]]
    return found


def covered_lines(report: Path) -> dict[str, tuple[int, int]]:
    """Return the covered and the counted lines of every file in a report. XML is not parsed, only searched."""
    text = report.read_text(encoding="utf-8", errors="replace")
    if report.suffix == ".json":
        files = {name: item["lines"] for name, item in json.loads(text).items() if name != "total"}
        return {name: (int(lines["covered"]), int(lines["total"])) for name, lines in files.items()}
    lines: dict[str, dict[str, bool]] = defaultdict(dict)
    if report.suffix == ".info":
        name = ""
        for line in text.splitlines():
            if line.startswith("SF:"):
                name = line[3:]
            elif line.startswith("DA:"):
                number, count = line[3:].split(",")[:2]
                lines[name][number] = lines[name].get(number, False) or count != "0"
    elif "<sourcefile" in text:
        result = {}
        for package in re.split(r"<package\b", text)[1:]:
            folder = re.match(r"[^>]*\bname=\"([^\"]*)\"", package)
            for name, body in re.findall(r"<sourcefile name=\"([^\"]+)\">(.*?)</sourcefile>", package, re.DOTALL):
                counter = re.search(r"type=\"LINE\" missed=\"(\d+)\" covered=\"(\d+)\"", body)
                if counter and folder:
                    missed, covered = map(int, counter.groups())
                    result[f"{folder.group(1)}/{name}"] = (covered, missed + covered)
        return result
    else:
        for block in re.split(r"<class\b", text)[1:]:
            name = re.match(r"[^>]*\bfilename=\"([^\"]+)\"", block)
            for number, hits in re.findall(r"<line\b[^>]*?\bnumber=\"(\d+)\"[^>]*?\bhits=\"(\d+)\"", block):
                if name:
                    lines[name.group(1)][number] = lines[name.group(1)].get(number, False) or hits != "0"
    return {name: (sum(seen.values()), len(seen)) for name, seen in lines.items()}


def known_name(name: str, folder: str, known: set[str], endings: dict[str, list[str]]) -> str | None:
    """Match a file name of a report, which may be absolute, relative to a package or from another machine."""
    parts = [part for part in name.replace("\\", "/").split("/") if part not in {"", "."}]
    above = [part for part in folder.split("/") if part]
    for depth in range(len(above), -1, -1):
        candidate = "/".join([*above[:depth], *parts])
        if candidate in known:
            return candidate
    for start in range(len(parts)):
        ending = "/".join(parts[start:])
        if ending in known:
            return ending
        same = [entry for entry in endings.get(parts[-1], []) if entry == ending or entry.endswith("/" + ending)]
        if same:
            return same[0] if len(same) == 1 else None
    return None


def read_coverage(folder: Path, entries: list[dict[str, Any]], by_run: bool = False) -> list[dict[str, Any]]:
    """Read the reports in a folder, oldest first, and write the share of covered lines into the entries."""
    by_name = {entry["file"]: entry for entry in entries}
    endings: dict[str, list[str]] = defaultdict(list)
    for name in by_name:
        endings[name.rsplit("/", 1)[-1]].append(name)
    result = []
    for report in sorted(coverage_reports(folder), key=lambda path: path.stat().st_mtime):
        name = report.relative_to(folder).as_posix()
        record: dict[str, Any] = {
            "report": name,
            "date": f"{datetime.date.fromtimestamp(report.stat().st_mtime):%Y-%m-%d}",
            "from": "the run of this assessment" if by_run else "a file that was already there",
        }
        if report.stat().st_size > REPORT_LIMIT:
            result.append({**record, "unreadable": "too large"})
            continue
        try:
            files = covered_lines(report)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            result.append({**record, "unreadable": type(error).__name__})
            continue
        matched = 0
        for reported, (covered, total) in files.items():
            own = known_name(reported, name.rpartition("/")[0], set(by_name), endings)
            if own and total:
                by_name[own]["covered_percent"] = round(100 * covered / total, 1)
                matched += 1
        covered, total = (sum(pair[index] for pair in files.values()) for index in (0, 1))
        if total:
            record |= {"lines": total, "percent": round(100 * covered / total, 1)}
        result.append({**record, "files": len(files), "files_matched": matched})
    return result


def all_coverage(inventory: dict[str, Any], out: Path) -> list[dict[str, Any]]:
    """Read ready-made reports, then those of `run_tests.py`, which replace older numbers."""
    records = []
    for by_run in (False, True):
        for repository in inventory["repositories"]:
            prefix = repository["prefix"]
            folder = out / TEST_RUN_FOLDER / repository["name"] if by_run else Path(repository["path"])
            entries = [entry for entry in inventory["files"] if entry["file"].startswith(prefix)]
            local = [{"file": entry["file"].removeprefix(prefix)} for entry in entries]
            found = read_coverage(folder, local, by_run)
            for entry, copy in zip(entries, local):
                entry |= {key: value for key, value in copy.items() if key == "covered_percent"}
            records += [{**record, "report": prefix + record["report"]} for record in found]
    shutil.rmtree(out / TEST_RUN_FOLDER, ignore_errors=True)
    return records
