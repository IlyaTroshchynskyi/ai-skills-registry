"""Measure how much of the code has to change: lines, percent and files. `charts.py` draws it."""

from __future__ import annotations

from assess.constants import Json
from assess.parts import Files, by_hand, place_of, under

CODE = {"source", "migration"}
TESTS = {"test"}

Places = dict[str, set[int]]


def changed_lines(files: Files, finding: Json) -> Places:
    """Return the present lines that a fix changes, by file. A file or folder without lines counts in full."""
    result: Places = {}
    for text in finding["change"].get("files") or []:
        name, span = place_of(files, text)
        for one in [name] if files.path(name) else files.inside(name):
            count = files.entries.get(one, {}).get("lines", 0)
            first, last = span or (1, count)
            result.setdefault(one, set()).update(range(first, min(last, count) + 1))
    return result


def joined(files: Files, findings: list[Json]) -> Places:
    result: Places = {}
    for finding in findings:
        for name, lines in changed_lines(files, finding).items():
            result.setdefault(name, set()).update(lines)
    return result


def share(lines: int, total: int) -> str:
    percent = 100 * lines / total
    return "0" if not lines else "<0.1" if percent < 0.1 else ">99.9" if 99.9 < percent < 100 else f"{percent:.1f}"


def measure(sizes: dict[str, int], groups: dict[str, Places]) -> Json | None:
    """Put every line and every file into the first group that names it."""
    total = sum(sizes.values())
    if not total:
        return None
    rows: dict[str, Json] = {}
    taken: Places = {}
    for name, places in groups.items():
        lines = files = 0
        for file in places.keys() & sizes.keys():
            fresh = places[file] - taken.get(file, set())
            lines += len(fresh)
            files += file not in taken
            taken.setdefault(file, set()).update(fresh)
        rows[name] = {"lines": lines, "files": files}
    changed = sum(row["lines"] for row in rows.values())
    rows["stays"] = {"lines": total - changed, "files": len(sizes) - len(taken)}
    for row in rows.values():
        row["percent"] = share(row["lines"], total)
    if not rows["rewrite"]["lines"]:
        del rows["rewrite"]
    return {"lines": total, "rows": rows}


def code_to_change(files: Files, replaced: set[str], left_out: list[str], now: list[Json], later: list[Json]) -> Json:
    """Measure the fixes against the code. `replaced` holds the source files of parts to rewrite."""
    whole = lambda name: set(range(1, files.entries[name].get("lines", 0) + 1))
    first, second = joined(files, now), joined(files, later)
    groups = {"rewrite": {name: whole(name) for name in replaced}, "before_new_features": first, "can_wait": second}

    def sizes(kinds: set[str]) -> dict[str, int]:
        return {
            name: entry["lines"]
            for name, entry in files.entries.items()
            if entry["kind"] in kinds and entry.get("lines") and by_hand(entry) and not under(name, left_out)
        }

    code_and_tests = sizes(CODE | TESTS)
    new = lambda findings: sum(int(finding["change"].get("new_files") or 0) for finding in findings)
    named = [place_of(files, text) for one in [*now, *later] for text in one["change"].get("files") or []]
    return {
        "without_tests": measure(sizes(CODE), groups),
        "not_in_the_chart": {
            "new_files": {"before_new_features": new(now), "can_wait": new(later)},
            "settings_and_documents": {
                "before_new_features": len(first.keys() - code_and_tests.keys()),
                "can_wait": len(second.keys() - first.keys() - code_and_tests.keys()),
            },
        },
        "named_without_lines": len({name for name, span in named if not span}),
    }
