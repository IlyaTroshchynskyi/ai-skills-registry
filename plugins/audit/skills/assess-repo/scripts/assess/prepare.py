"""Turn the plan into one task file for each agent."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from common.results import read_json, write_json

from assess.constants import (
    BUGS_ID,
    BUGS_PREFIX,
    DOCKER_OR_PIPELINE,
    INFRA_ID,
    LARGEST,
    MODEL_SIGNAL,
    PROJECT_ID,
    RISKS,
    SETTINGS_FILE,
    SETUP_LEADS,
    Json,
)
from assess.parts import (
    Files,
    by_hand,
    expected_signs,
    folder_of,
    needs_support_dates,
    owners,
    parts_of,
    rules_for,
    setup_owner,
    under,
)


def leads_for(part: Json, scan: Json, files: set[str], owner_of: dict[str, str]) -> list[Json]:
    """Whoever assesses the setup also gets what concerns no part: lock files and settings."""
    infra = part["id"] == INFRA_ID
    setup = infra or part.get("setup")
    nobody = lambda hit: hit["kind"] in SETUP_LEADS and hit["file"] not in owner_of
    mine = [hit for hit in scan["hits"] if hit["file"] in files or (setup and nobody(hit))]
    sizes = [hit for hit in mine if hit["kind"] == "size"]
    by_branches = sorted(sizes, key=lambda hit: -hit["branches"])[:LARGEST]
    kept = [] if infra else [hit for hit in sizes if hit in sizes[:LARGEST] or hit in by_branches]
    return [hit for hit in mine if hit["kind"] != "size"] + kept


def expand(files: Files, names: Iterable[str], owner: str) -> list[str]:
    """Turn a list of files and folders into files. A name that leads nowhere stops the run."""
    result: list[str] = []
    for name in names:
        found = [name] if name in files.entries else files.inside(name)
        if not found:
            raise SystemExit(f"{owner}: must_read names something that does not exist or has no files: {name}")
        result += found
    return list(dict.fromkeys(result))


def worth_reading(entry: Json) -> bool:
    if not by_hand(entry) or entry["kind"] == "test":
        return False
    return entry["kind"] in {"manifest", "migration", "infrastructure"} or bool(RISKS & set(entry.get("signals", [])))


def for_infrastructure(name: str, entry: Json) -> bool:
    base = name.rsplit("/", 1)[-1].upper()
    return entry["kind"] in {"infrastructure", "manifest"} or (
        entry["kind"] == "document" and base.startswith("README")
    )


def for_setup(name: str, entry: Json) -> bool:
    return entry["kind"] != "infrastructure" or bool(SETTINGS_FILE.search(name) or DOCKER_OR_PIPELINE.search(name))


def check_language_model(files: Files, part: Json, own: list[str]) -> None:
    """Stop if the plan is silent about a model that the files show: its criteria must not vanish unnoticed."""
    if "language_model" in part or part.get("criteria") or part["id"] == INFRA_ID:
        return
    entries = {name: files.entries[name] for name in own}
    calls = [
        name for name, one in entries.items() if one["kind"] == "source" and MODEL_SIGNAL in one.get("signals", [])
    ]
    if calls:
        raise SystemExit(
            f'{part["id"]}: say "language_model": true or false in plan.json. These files look as if they use a '
            f"language model, a search for it or tools for agents: {', '.join(calls[:LARGEST])}"
        )


def prepare(out: Path) -> Json:
    plan, inventory = read_json(out / "plan.json"), read_json(out / "inventory.json")
    files = Files(inventory)
    scan = read_json(out / "scan.json") if (out / "scan.json").is_file() else {"hits": [], "tools": []}
    names = [part["id"] for part in parts_of(plan)]
    prefixes = [part["prefix"] for part in parts_of(plan)]
    if len(set(names)) != len(names) or len(set(prefixes)) != len(prefixes):
        raise SystemExit("component ids and prefixes must be unique")
    if {BUGS_ID, PROJECT_ID} & set(names) or BUGS_PREFIX in prefixes:
        raise SystemExit(f"the ids {BUGS_ID} and {PROJECT_ID} and the prefix {BUGS_PREFIX} have a meaning of their own")
    left_out = [item["path"] for item in plan.get("left_out") or []]
    owner_of = owners(files, plan)
    taken: set[str] = set()
    lists: Json = {}
    tasks = {}
    for number, part in enumerate(parts_of(plan)):
        infra = part["id"] == INFRA_ID
        if infra:
            own = [name for name, entry in files.entries.items() if for_infrastructure(name, entry)]
            own += [name for name in part.get("files") or [] if name not in own]
        else:
            own = [name for name, owner in owner_of.items() if owner == part["id"]]
            shared = [name for name, entry in files.entries.items() if for_infrastructure(name, entry)]
            own += [name for name in shared if part.get("setup") and name not in own]
        own = [name for name in own if not under(name, left_out)]
        check_language_model(files, part, own)
        chosen = expand(files, part.get("must_read") or [], part["id"])
        wanted = chosen or [
            name
            for name in own
            if infra or (worth_reading(files.entries[name]) and files.entries[name]["kind"] != "infrastructure")
        ]
        if part.get("setup"):
            first = [name for name in shared if name in own and for_setup(name, files.entries[name])]
            wanted = list(dict.fromkeys([*wanted, *first]))
        taken |= set(own) | set(wanted)
        tests = [name for name in own if name not in set(wanted) and files.entries[name]["kind"] == "test"]
        other = [name for name in own if name not in {*wanted, *tests} and by_hand(files.entries[name])]
        task = {
            "read_first": [str(out / "rules" / name) for name in rules_for(part)],
            **where_files_are(files),
            "component": part["id"],
            "prefix": part["prefix"],
            "about": part.get("about", ""),
            "critical_scenarios": part.get("critical_scenarios") or [],
            "other_components": {
                one["id"]: one.get("paths") or [] for one in parts_of(plan) if one["id"] != part["id"]
            },
            "writes_shared_findings_with": [] if infra else [one["id"] for one in plan["components"][number + 1 :]],
            "setup_belongs_to": setup_owner(plan),
            "infrastructure_is_assessed": bool(plan.get("infrastructure")),
            "left_out": plan.get("left_out") or [],
            "stage": plan.get("stage", "unknown"),
            "requirements": plan.get("requirements") or [],
            "answers_from_the_user": plan.get("answers") or {},
            "language": plan["language"],
            "signs": expected_signs(part),
            "must_read": [described(name, files.entries[name]) for name in wanted],
            "other_files": count_by_folder(other),
            "tests": count_by_folder(tests),
            "leads": leads_for(part, scan, set(own) | set(wanted), owner_of),
            "tools": scan["tools"],
            "coverage_reports": scan.get("coverage") or [],
            "test_runs": test_runs(out),
            **({"support_dates": support_dates(out)} if needs_support_dates(part) else {}),
            "write_result_to": str(out / "agents" / f"{part['id']}.json"),
        }
        write_json(out / "tasks" / f"{part['id']}.json", task)
        lists[part["id"]] = {"other_files": other, "tests": tests}
        lines = sum(files.entries[name].get("lines", 0) for name in wanted)
        tasks[str(out / "tasks" / f"{part['id']}.json")] = {
            "must_read_files": len(wanted),
            "must_read_lines": lines,
            "other_files": len(other),
            "tests": len(tests),
        }
    write_json(out / "tasks" / "files.json", lists)
    nobody = [
        name
        for name, entry in files.entries.items()
        if name not in taken and not under(name, left_out) and entry["kind"] in {"source", "migration", "test"}
    ]
    return {"tasks": tasks, "source_files_in_no_component": nobody}


def count_by_folder(names: list[str]) -> dict[str, int]:
    return dict(sorted(Counter(map(folder_of, names)).items()))


def where_files_are(files: Files) -> Json:
    if len(files.names) == 1:
        return {"repository": next(iter(files.names.values()))}
    return {"repositories": files.names}


def described(name: str, entry: Json) -> Json:
    result = {"file": name, "lines": entry.get("lines"), "signals": entry.get("signals", [])}
    if "covered_percent" in entry:
        result["covered_percent"] = entry["covered_percent"]
    return result


def support_dates(out: Path) -> str | None:
    table = out / "end-of-support.json"
    return str(table) if table.is_file() else None


def test_runs(out: Path) -> list[Json]:
    return read_json(out / "tests.json") if (out / "tests.json").is_file() else []
