"""Put everything together into assessment.json: statuses after review, levels, verdicts and the scope of work."""

from __future__ import annotations

from pathlib import Path

from common.results import read_json, write_json

from assess.answers import reviews
from assess.checking import coverage
from assess.constants import (
    ALWAYS,
    BUGS_ID,
    CHECKS,
    HOLDS,
    INFRA_ID,
    NOT_RUN,
    PROJECT_ID,
    QUOTED,
    REVIEWS,
    SEVERITIES,
    Json,
)
from assess.diagram import CODE
from assess.masking import mask_secrets
from assess.merging import accepted_merges, is_bug
from assess.parts import Files, owners, parts_of, setup_owner, under, with_bugs
from assess.prepare import test_runs
from assess.review import covering, effective_answer, needs_review, usable
from assess.rework import amount, before_new_features, scope_of_work, size_of, sources_of
from assess.strengths import done_well, sound_strengths
from assess.validation import is_bad
from assess.verdicts import agents_note, component_verdict, level, possible_duplicates, system_verdict


def grade(out: Path, session: str | None) -> Json:
    plan, inventory = read_json(out / "plan.json"), read_json(out / "inventory.json")
    files = Files(inventory)
    decisions = read_json(out / "decisions.json") if (out / "decisions.json").is_file() else {}
    answers, unreadable = reviews(out)
    covered = coverage(out, plan, session)
    ids = {part["id"] for part in parts_of(plan)}
    components, everything = [], []
    results: dict[str, Json] = {}
    found: dict[str, list[Json]] = {}
    for part in with_bugs(out, plan):
        result, dropped = usable(out, files, part, ids)
        results[part["id"]] = result
        found[part["id"]] = []
        for finding in result["findings"]:
            review = answers.get(finding["id"]) or {}
            unchecked = "not reviewed" if needs_review(finding, result) else QUOTED
            status = REVIEWS.get(review.get("answer", ""), unchecked)
            extra = {"status": status, "review": review.get("reason"), "rework": size_of(files, finding)}
            found[part["id"]].append({**finding, **extra})
        everything += found[part["id"]] + [{**finding, "status": "dropped"} for finding in dropped]
    merged, merge_ignored = accepted_merges(decisions.get("merge") or {}, plan, results, everything)
    home = {one.get("id"): one.get("component") for one in everything}
    moved = {one: home[target] for one, target in merged.items() if home[one] != home[target]}
    parts = [*parts_of(plan), *split_setup(plan, results, found)]
    levels_of: dict[str, dict[str, Json]] = {}
    signs_of: dict[str, dict[str, Json]] = {}
    pool = {**found, **({} if plan.get("infrastructure") else everything_of_first(plan, found))}
    for part in parts:
        signs_of[part["id"]], levels_of[part["id"]] = after_review(part["id"], results, pool, moved)
    owner_of = owners(files, plan)
    first: set[str] = set()
    build = {code: item for code, item in levels_of[parts[-1]["id"]].items() if code == "BLD"}
    for part in parts:
        result, findings, levels = results[part["id"]], found[part["id"]], levels_of[part["id"]]
        result, behind = with_case_from_setup(part["id"], parts[-1]["id"], results, found)
        accepted = set((decisions.get("accepted_gaps") or {}).get(part["id"]) or [])
        seen = covered[setup_owner(plan) if part["id"] == PROJECT_ID else part["id"]]
        # Reading a part of a file is not reading it.
        unread = [name for name in [*seen["not_opened"], *seen["opened_in_part"]] if name not in accepted]
        deciding = [one for one in [*findings, *behind] if one["id"] not in merged]
        verdict = component_verdict(part, result, levels, deciding, [] if part["id"] == PROJECT_ID else unread)
        mine = [one for one in findings if one["status"] in HOLDS and one["id"] not in merged]
        mine_first = [one for one in mine if before_new_features(one, verdict, levels)]
        first |= {one["id"] for one in mine_first}
        item = {
            "id": part["id"],
            "about": part.get("about", ""),
            "levels": levels,
            "signs": signs_of[part["id"]],
            "verdict": verdict,
            "rework": {
                "before_new_features": amount(files, mine_first),
                "all_findings": amount(files, mine),
                "source_files": sources_of(files, owner_of, part["id"]),
            },
            "coverage": seen,
            "strengths": sound_strengths(files, result),
            **{key: result.get(key) or [] for key in ("questions", "facts", "noticed")},
            "licence": result.get("licence"),
        }
        if part["id"] not in {INFRA_ID, PROJECT_ID}:
            item["agents_note"] = agents_note({**build, **levels}, signs_of[part["id"]])
        elif part["id"] == INFRA_ID and verdict["verdict"] == "keep" and not has_infrastructure(files):
            reasons = ["the repository has no infrastructure files, and its setup has no defect that decides"]
            item["verdict"] = {"verdict": "no verdict", "confidence": None, "because": reasons}
        components.append(item)
    runs = test_runs(out)
    code_of: dict[str, list[str]] = {}
    for name, owner in owner_of.items():
        if files.entries[name]["kind"] in CODE:
            code_of.setdefault(owner, []).append(name)
    for item in components:
        # The project and the infrastructure have no code of their own: for them all of it has to pass.
        code = code_of.get(item["id"]) or [name for names in code_of.values() for name in names]
        open_checks = [what for what in CHECKS if not passed(inventory, runs, code, what)]
        if plan.get("no_build") and open_checks == ["build"]:
            open_checks = []
        conditions = item["verdict"].get("conditions") or []
        if NOT_RUN in conditions and len(open_checks) < len(CHECKS):
            rest = [text for text in conditions if text != NOT_RUN]
            item["verdict"]["conditions"] = [*(CHECKS[what] for what in open_checks), *rest]
    for finding in everything:
        if finding.get("id") in merged and finding["status"] in HOLDS:
            finding |= {"status": "merged", "merged_into": merged[finding["id"]]}
    order = {name: number for number, name in enumerate(SEVERITIES)}
    everything.sort(key=lambda finding: (order.get(finding.get("severity"), 9), str(finding.get("id"))))
    held = [finding for finding in everything if finding["status"] in HOLDS and not is_bug(finding)]
    result = {
        "repositories": inventory["repositories"],
        "scope": plan.get("scope", "everything"),
        "left_out": plan.get("left_out") or [],
        "infrastructure": "assessed" if plan.get("infrastructure") else "not assessed",
        "system": system_verdict(plan, components, held, decisions),
        "scope_of_work": scope_of_work(
            files, plan, owner_of, components, first, [one for one in everything if not is_bug(one)]
        ),
        "done_well": done_well(files, components, [one for one in everything if not is_bug(one)]),
        "components": components,
        "findings": [finding for finding in everything if not is_bug(finding)],
        "bugs": [finding for finding in everything if is_bug(finding)] if plan.get("bugs") else "not searched for",
        "possible_duplicates": possible_duplicates(everything),
        "merge_ignored": merge_ignored,
        "review_files_unreadable": unreadable,
        "tests": runs or "not run",
        **({"bug_search": covered[BUGS_ID]} if BUGS_ID in covered else {}),
        **scanned(out),
    }
    write_json(out / "assessment.json", result)
    mask_secrets(out, files)
    return result


def passed(inventory: Json, runs: list[Json], code: list[str], what: str) -> bool:
    """Tell whether all of the code lies in folders whose build or tests passed, and none of it where they failed."""
    prefixes = {item["name"]: item["prefix"] for item in inventory["repositories"]}
    places: dict[bool, list[str]] = {True: [], False: []}
    for run in runs:
        # A mistake in our command, or what could not be started, says nothing about the project.
        ours = run["result"] == "not started" or "replaced_by" in run
        if run["repository"] in prefixes and run.get("what", "tests") == what and not ours:
            folder = "" if run["folder"] == "." else run["folder"]
            places[run["result"] == "passed"].append(prefixes[run["repository"]] + folder)
    return bool(code) and all(under(name, places[True]) and not under(name, places[False]) for name in code)


def scanned(out: Path) -> Json:
    scan = read_json(out / "scan.json") if (out / "scan.json").is_file() else {}
    return {
        "tools": scan.get("tools") or [],
        "coverage_reports": scan.get("coverage") or [],
        "support_dates": scan.get("support_dates") or {"status": "not downloaded"},
    }


def has_infrastructure(files: Files) -> bool:
    return any(entry["kind"] == "infrastructure" for entry in files.entries.values())


def split_setup(plan: Json, results: dict[str, Json], found: dict[str, list[Json]]) -> list[Json]:
    """Give the setup of the project a line of its own, so that an old platform does not spoil the first part."""
    if plan.get("infrastructure"):
        return []
    first = results[plan["components"][0]["id"]]
    signs = first.get("signs") or {}
    of_project = {sign: item for sign, item in signs.items() if sign[:3] in ALWAYS}
    if not of_project:
        return []
    results[PROJECT_ID] = {"signs": of_project, "findings": [], "licence": first.pop("licence", None)}
    first["signs"] = {sign: item for sign, item in signs.items() if sign not in of_project}
    everything = found[plan["components"][0]["id"]]
    found[PROJECT_ID] = [one for one in everything if one["criterion"] in ALWAYS]
    everything[:] = [one for one in everything if one["criterion"] not in ALWAYS]
    return [
        {
            "id": PROJECT_ID,
            "about": "build, Docker, dependencies, documents, CI/CD and secrets of the whole project",
            "paths": [],
        }
    ]


def everything_of_first(plan: Json, found: dict[str, list[Json]]) -> dict[str, list[Json]]:
    """One finding may answer signs of the first part and of the project."""
    first = plan["components"][0]["id"]
    both = [*found[first], *found.get(PROJECT_ID, [])]
    return {first: both, PROJECT_ID: both}


def with_case_from_setup(
    name: str, setup: str, results: dict[str, Json], found: dict[str, list[Json]]
) -> tuple[Json, list[Json]]:
    """Dependencies are assessed with the infrastructure, but a dead platform can be a cause to rewrite a part."""
    result = results[name]
    case = (results.get(setup) or {}).get("rewrite_case") if setup == INFRA_ID else None
    if not case or not case.get("for"):
        own = (result.get("rewrite_case") or {}).get("findings") or []
        return result, [one for one in found.get(PROJECT_ID, []) if one["id"] in own]
    if name == setup:
        return {**result, "rewrite_case": None}, []
    if case["for"] != name or result.get("rewrite_case"):
        return result, []
    return {**result, "rewrite_case": case}, [one for one in found[setup] if one["id"] in (case.get("findings") or [])]


def after_review(
    name: str, results: dict[str, Json], found: dict[str, list[Json]], moved: dict[str, str]
) -> tuple[dict[str, Json], dict[str, Json]]:
    """Correct the answers of one part by the fate of the findings behind them, and derive its levels."""
    signs: dict[str, Json] = {}
    for sign, item in (results[name].get("signs") or {}).items():
        behind = covering(sign, item, found.get(item["owner"], [])) if item.get("owner") else []
        behind += [finding for finding in found[name] if sign in finding["signs"]]
        statuses = [finding["status"] for finding in behind]
        answer = effective_answer(sign, item.get("answer"), statuses)
        owner = None if item.get("shared") else item.get("owner")
        held = [finding["id"] for finding in behind if finding["status"] in HOLDS]
        if held and all(one in moved for one in held):
            owner = moved[held[0]]
        elsewhere = bool(owner) and is_bad(sign, answer) and bool(HOLDS & set(statuses))
        answer = "n/a" if elsewhere else answer
        signs[sign] = {**item, "answer": answer, "findings": [finding["id"] for finding in behind]}
        if elsewhere:
            signs[sign]["counts_in"] = owner
        elif answer != item.get("answer"):
            signs[sign]["before_review"] = item.get("answer")
    levels = {code: level(signs, code) for code in dict.fromkeys(sign[:3] for sign in signs)}
    for sign, item in signs.items():
        if item.get("counts_in"):
            levels[sign[:3]].setdefault("elsewhere", []).extend(item["findings"])
    return signs, levels
