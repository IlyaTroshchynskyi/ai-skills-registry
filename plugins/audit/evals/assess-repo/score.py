"""Compare finished assessments of the test repository with expected.json.

    python3 -I score.py <repository> <results folder> [<another results folder> ...]

A defect counts as found when a finding that stayed in the report cites its place and one of its signs. Entries
of `also_true` with `only_a_bug` are single slips: they belong into `noticed` or, with `--bugs`, into the list of
bugs, never among the findings.
With two repositories (`make_fixture.py --split`) name both, separated by a comma.
Every other finding is printed with its claim for a person to judge: it is either real or invented. The list
`also_true` only helps with that: it matches the place and the criterion, not the meaning.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from itertools import combinations
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
NEAR = 3
HOLDS = {"confirmed", "quote checked"}


def real_path(repos: list[Path], file: str) -> Path:
    return next(repo / file for repo in repos if (repo / file).is_file())


def place_lines(repo: list[Path], file: str, text: str, length: int = 1) -> tuple[int, int]:
    lines = real_path(repo, file).read_text(encoding="utf-8").splitlines()
    for number, line in enumerate(lines, 1):
        if text in line:
            return number, number + length - 1
    raise SystemExit(f"{file}: no line with {text!r}")


def places_of(repo: list[Path], item: dict[str, Any]) -> list[tuple[str, int, int]]:
    return [
        (place["file"], *place_lines(repo, place["file"], place["text"], place.get("lines", 1)))
        for place in item["places"]
    ]


def spans(finding: dict[str, Any]) -> list[tuple[str, int, int]]:
    result: list[tuple[str, int, int]] = []
    for item in finding["evidence"]:
        if item.get("file"):
            first, _, last = str(item["lines"]).partition("-")
            result.append((item["file"], int(first), int(last or first)))
    return result


def touches(finding: dict[str, Any], file: str, first: int, last: int, near: int = 0) -> bool:
    return any(name == file and start <= last + near and end >= first - near for name, start, end in spans(finding))


def split_place(place: str, prefixes: list[str]) -> dict[str, str]:
    for prefix in prefixes:
        place = place.removeprefix(prefix)
    file, _, lines = place.partition(":")
    return {"file": file, "lines": lines.split(",")[0]} if re.match(r"\d+(-\d+)?", lines) else {}


def matches_sign(finding: dict[str, Any], signs: list[str]) -> bool:
    if "signs" not in finding:
        return True
    return any(own == sign or own.startswith(sign + "-") for own in finding["signs"] for sign in signs)


def score(repo: list[Path], folder: Path, expected: dict[str, Any]) -> dict[str, Any]:
    result = json.loads((folder / "assessment.json").read_text(encoding="utf-8"))
    prefixes = [item["prefix"] for item in result["repositories"] if item["prefix"]]
    bugs = result["bugs"] if isinstance(result["bugs"], list) else []
    everything = [*result["findings"], *bugs]
    for item in (item for finding in everything for item in finding["evidence"] if item.get("file")):
        for prefix in prefixes:
            item["file"] = item["file"].removeprefix(prefix)
    kept = [finding for finding in everything if finding["status"] in HOLDS]
    found: dict[str, list[str]] = {}
    used: set[str] = set()
    for defect in expected["defects"]:
        places = places_of(repo, defect)
        hits = [
            finding
            for finding in kept
            if matches_sign(finding, defect["signs"]) and any(touches(finding, *place, near=NEAR) for place in places)
        ]
        found[defect["id"]] = [finding["id"] for finding in hits]
        used |= {finding["id"] for finding in hits}
    complaints = []
    for good in expected["good_places"]:
        first, last = place_lines(repo, good["file"], good["text"], good["lines"])
        complaints += [
            (good["id"], finding["id"], finding["claim"])
            for finding in kept
            if finding["id"] not in used
            and matches_sign(finding, good["signs"])
            and touches(finding, good["file"], first, last)
        ]
    known = {}
    for item in expected["also_true"]:
        places = places_of(repo, item)
        known |= {
            finding["id"]: item["id"]
            for finding in kept
            if finding["id"] not in used
            and matches_sign(finding, item["signs"])
            and any(touches(finding, *place, near=1) for place in places)
        }
    slips = {}
    for item in (item for item in expected["also_true"] if item.get("only_a_bug")):
        places = places_of(repo, item)
        hits = [finding["id"] for finding in kept if any(touches(finding, *place, near=1) for place in places)]
        seen = [
            note["what"]
            for part in result["components"]
            for note in part["noticed"]
            if any(touches({"evidence": [split_place(note["place"], prefixes)]}, *place, near=NEAR) for place in places)
        ]
        slips[item["id"]] = {"what": item["what"], "findings here": hits, "noticed here": seen}
    answers = {
        sign: item["answer"]
        for part in result["components"]
        for sign, item in part["signs"].items()
        if sign in {entry["sign"] for entry in expected["never_yes"]}
    }
    return {
        "found": found,
        "known": known,
        "slips": slips,
        "claims": {finding["id"]: finding["claim"] for finding in kept},
        "severity_of": {
            key: next((finding["severity"] for finding in kept if finding["id"] in hits), None)
            for key, hits in found.items()
        },
        "other": [finding for finding in kept if finding["id"] not in used | known.keys()],
        "complaints": [item for item in complaints if item[1] not in known],
        "severity": Counter(finding["severity"] for finding in kept),
        "merged": sum(finding["status"] == "merged" for finding in everything),
        "bugs": len(bugs),
        "noticed": [(part["id"], item["what"]) for part in result["components"] for item in part["noticed"]],
        "sizes": {finding["id"]: finding["rework"]["size"] for finding in kept},
        "rework": result["scope_of_work"],
        "wrong_yes": [sign for sign, answer in answers.items() if answer == "yes"],
        "levels": {
            (part["id"], code): level["result"]
            for part in result["components"]
            for code, level in part["levels"].items()
        },
        "verdicts": {part["id"]: part["verdict"]["verdict"] for part in result["components"]},
        "system": result["system"]["verdict"],
        "not_kept": [finding for finding in everything if finding["status"] not in HOLDS],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("repository", type=lambda text: [Path(name) for name in text.split(",")])
    parser.add_argument("results", type=Path, nargs="+")
    options = parser.parse_args()
    expected = json.loads((HERE / "expected.json").read_text(encoding="utf-8"))
    runs = {folder.name: score(options.repository, folder, expected) for folder in options.results}

    print("## Planted defects")
    for defect in expected["defects"]:
        cells = [",".join(run["found"][defect["id"]]) or "MISSED" for run in runs.values()]
        print(f"{defect['id']} {defect['severity']:<8} {' | '.join(cells)} | {defect['what']}")
    for name, run in runs.items():
        total = sum(bool(hits) for hits in run["found"].values())
        print(f"\n## {name}: {total} of {len(run['found'])} found")
        print(f"verdicts: {run['verdicts']}, system: {run['system']}")
        print("complaints about good places:", run["complaints"] or "none")
        print("signs that must not be 'yes':", run["wrong_yes"] or "none")
        print(f"severity: {dict(run['severity'])}, merged as duplicates: {run['merged']}, bugs: {run['bugs']}")
        print(f"rework: {run['rework']}")
        print(f"noticed in passing: {run['noticed'] or 'none'}")
        for key, slip in run["slips"].items():
            print(f"  single slip {key}: {slip}")
        print(f"like something true that was not planted: {len(run['known'])}")
        for one, two in run["known"].items():
            print(f"  {two} {one} {run['claims'][one]}")
        print("not in any list, judge by hand:", "" if run["other"] else "none")
        for finding in run["other"]:
            place = finding["evidence"][0]
            print(
                f"  {finding['id']} {finding['severity']} {'/'.join(finding.get('signs', ['bug']))}"
                f" {place.get('file', 'search')}:{place.get('lines', '')} {finding['claim']}"
            )
        print("dropped or unproven:", [(item["id"], item["status"]) for item in run["not_kept"]] or "none")
    for (first, one), (second, two) in combinations(runs.items(), 2):
        print(f"\n## {first} against {second}")
        keys = sorted(one["levels"].keys() | two["levels"].keys())
        different = [
            (key, one["levels"].get(key), two["levels"].get(key))
            for key in keys
            if one["levels"].get(key) != two["levels"].get(key)
        ]
        print(f"levels that differ: {len(different)} of {len(keys)}")
        for (component, code), left, right in different:
            print(f"  {component} {code}: {left} / {right}")
        only = {
            name: [key for key, hits in run["found"].items() if hits] for name, run in ((first, one), (second, two))
        }
        grades = [
            (key, one["severity_of"][key], two["severity_of"][key])
            for key in one["found"]
            if one["found"][key] and two["found"][key] and one["severity_of"][key] != two["severity_of"][key]
        ]
        print("severity that differs:", grades or "none")
        print("defects found by one run only:", sorted(set(only[first]) ^ set(only[second])) or "none")


if __name__ == "__main__":
    main()
