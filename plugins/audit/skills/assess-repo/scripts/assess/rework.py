"""The size of each fix and the scope of work, for a part and for the whole system."""

from __future__ import annotations

from collections import Counter

from assess.constants import ALWAYS, HOLDS, SIZES, Json
from assess.diagram import CODE, changed_lines, code_to_change
from assess.parts import Files, place_of
from assess.verdicts import broken_criteria


def size_of(files: Files, finding: Json) -> Json:
    """Derive the size of a change from facts: what moves, who else must change, in how many files."""
    change = finding["change"]
    places = changed_lines(files, finding)
    new = int(change.get("new_files") or 0)
    beside_tests = {name for name in places if files.entries.get(name, {}).get("kind") != "test"} or places.keys()
    count = len(beside_tests) + new
    moves = change["edit"] == "structure"
    if change.get("breaks") or (moves and count > 1):
        size = SIZES[2]
    else:
        size = SIZES[1] if moves or count > 1 else SIZES[0]
    whole_folders = any(not files.path(place_of(files, text)[0]) for text in change.get("files") or [])
    lines = sum(len(numbers) for numbers in places.values())
    return {
        "size": size,
        "files": len(places) + new,
        "lines": lines,
        "at_most": whole_folders,
        "tests": change["tests"],
    }


def amount(files: Files, findings: list[Json]) -> Json:
    names = {name for finding in findings for name in changed_lines(files, finding)}
    sizes = Counter(size_of(files, finding)["size"] for finding in findings)
    return {
        "fixes": len(findings),
        "sizes": {size: sizes[size] for size in SIZES if sizes[size]},
        "files": len(names) + sum(int(finding["change"].get("new_files") or 0) for finding in findings),
        "without_tests": sum(finding["change"]["tests"] == "no" for finding in findings),
    }


def before_new_features(finding: Json, verdict: Json, levels: dict[str, Json]) -> bool:
    """Tell whether the finding stands between the present state and `keep`, or is a reason for a rewrite."""
    broken = set(broken_criteria(levels))
    return (
        finding["severity"] in {"critical", "high"}
        or finding["id"] in (verdict.get("because") or [])
        or any(sign[:3] in broken and sign[4] in "NMA" for sign in finding["signs"])
    )


def sources_of(files: Files, owner_of: dict[str, str], part: str) -> int:
    return sum(owner == part and files.entries[name]["kind"] in CODE for name, owner in owner_of.items())


def scope_of_work(
    files: Files,
    plan: Json,
    owner_of: dict[str, str],
    components: list[Json],
    first: set[str],
    findings: list[Json],
) -> Json:
    """Sum up the work over the whole system for the first lines of the report."""
    rewritten = {
        item["id"]: item["rework"]["source_files"] for item in components if item["verdict"]["verdict"] == "rewrite"
    }
    old_code = {name for name, owner in owner_of.items() if owner in rewritten and files.entries[name]["kind"] in CODE}
    left_out = [item["path"] for item in plan.get("left_out") or []]
    replaced = lambda finding: finding["component"] in rewritten and finding["criterion"] not in ALWAYS
    held = [finding for finding in findings if finding["status"] in HOLDS and not replaced(finding)]
    now = [finding for finding in held if finding["id"] in first]
    later = [finding for finding in held if finding["id"] not in first]
    weight = lambda finding: (SIZES.index(finding["rework"]["size"]), finding["rework"]["files"])
    largest = sorted(now or later, key=weight, reverse=True)[:3]
    counted = Counter(finding["status"] for finding in findings)
    return {
        "extent": max((finding["rework"]["size"] for finding in now), key=SIZES.index, default="nothing"),
        "before_new_features": amount(files, now),
        "can_wait": amount(files, later),
        "code_to_change": code_to_change(files, old_code, left_out, now, later),
        "largest": [
            {"id": one["id"], "component": one["component"], "claim": one["claim"], "fix": one["fix"], **one["rework"]}
            for one in largest
        ],
        "parts_to_rewrite": rewritten,
        "source_files": sum(item["rework"]["source_files"] for item in components),
        "not_counted": {
            status: counted[status] for status in ("not reviewed", "unproven", "dropped") if counted[status]
        },
    }
