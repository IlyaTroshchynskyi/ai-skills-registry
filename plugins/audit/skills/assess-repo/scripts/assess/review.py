"""Choose what the reviewer checks, write the tasks of the reviewer and the bug finder, and apply the answers."""

from __future__ import annotations

from pathlib import Path

from common.results import read_json, write_json

from assess.answers import read_result
from assess.constants import ANSWERS, BUGS_ID, BUGS_PREFIX, DECIDING, HOLDS, TOP_SIGNS, Json
from assess.parts import Files, expected_signs, files_of, line_range, parts_of, with_bugs
from assess.prepare import where_files_are
from assess.validation import finding_errors, is_bad, lacks_place


def covering(sign: str, answer: Json, findings: list[Json]) -> list[Json]:
    """Return the owner's findings behind an answer: those that name the sign, otherwise the closest by place."""
    named = [finding for finding in findings if sign in (finding.get("signs") or [])]
    if named:
        return named
    places = [str(place).rpartition(":") for place in answer.get("evidence") or []]
    shares: list[tuple[float, Json]] = []
    for finding in findings:
        total = 0.0
        for file, _, lines in places:
            one = line_range(lines)
            spans = [
                line_range(item.get("lines")) for item in finding.get("evidence") or [] if item.get("file") == file
            ]
            total += max((common_part(one, two) for two in spans if one and two), default=0.0)
        shares.append((total, finding))
    best = max((share for share, _ in shares), default=0.0)
    return [finding for share, finding in shares if share == best and best > 0]


def common_part(one: tuple[int, int], two: tuple[int, int]) -> float:
    common = min(one[1], two[1]) - max(one[0], two[0]) + 1
    return max(common, 0) / (max(one[1], two[1]) - min(one[0], two[0]) + 1)


def usable(out: Path, files: Files, part: Json, parts: set[str]) -> tuple[Json, list[Json]]:
    result = read_result(out, part["id"]) or {"signs": {}, "findings": []}
    known = set(expected_signs(part))
    good, bad = [], []
    for finding in result.get("findings") or []:
        errors = finding_errors(files, part, finding, known, parts)
        (bad if errors else good).append({**finding, "errors": errors} if errors else finding)
    signs = result.get("signs") or {}
    if signs:
        # What was not answered is unknown. Left out, it would count as a good answer.
        silent = {"answer": "cannot tell", "note": "the assessor gave no valid answer"}
        answered = {sign for sign, item in signs.items() if item.get("answer") in ANSWERS}
        signs = {**signs, **{sign: silent for sign in expected_signs(part) if sign not in answered}}
    # An answer that breaks this rule after the check must not end in `keep`.
    gaps = [
        {"what": f"{sign}: no file says where the answers of the model are evaluated", "could_change_verdict": True}
        for sign, item in signs.items()
        if lacks_place(files, sign, item)
    ]
    return {**result, "signs": signs, "findings": good, "gaps": [*(result.get("gaps") or []), *gaps]}, bad


def needs_review(finding: Json, result: Json) -> bool:
    """One reviewer checks what decides the verdict. For the rest the script has compared the quotes."""
    signs = finding.get("signs") or []
    return (
        finding["severity"] in {"critical", "high"}
        or bool(TOP_SIGNS & set(signs))
        or any(sign[4] == "M" or (sign[:3] in DECIDING and sign[4] in "NA") for sign in signs)
        or finding["id"] in ((result.get("rewrite_case") or {}).get("findings") or [])
    )


def bug_task(out: Path) -> Json:
    plan, files = read_json(out / "plan.json"), files_of(out)
    if not plan.get("bugs"):
        raise SystemExit('the plan does not ask for bugs: set "bugs": true in plan.json')
    results = {part["id"]: read_result(out, part["id"]) or {} for part in parts_of(plan)}
    task = {
        "read_first": [str(out / "rules" / name) for name in ("bug-guide.md", "assessor-guide.md", "verdict-rules.md")],
        **where_files_are(files),
        "prefix": BUGS_PREFIX,
        "components": {
            part["id"]: {
                "about": part.get("about", ""),
                "paths": part.get("paths") or [],
                "critical_scenarios": part.get("critical_scenarios") or [],
            }
            for part in parts_of(plan)
        },
        "left_out": plan.get("left_out") or [],
        "language": plan["language"],
        "noticed": [
            {"component": name, **item} for name, result in results.items() for item in result.get("noticed") or []
        ],
        "already_reported": [
            {key: finding.get(key) for key in ("id", "claim")}
            for result in results.values()
            for finding in result.get("findings") or []
        ],
        "must_read": [],
        "write_result_to": str(out / "agents" / f"{BUGS_ID}.json"),
    }
    write_json(out / "tasks" / f"{BUGS_ID}.json", task)
    return {"task": str(out / "tasks" / f"{BUGS_ID}.json"), "noticed": len(task["noticed"])}


def review_task(out: Path) -> Json:
    plan, files = read_json(out / "plan.json"), files_of(out)
    ids = {part["id"] for part in parts_of(plan)}
    claims, left = [], 0
    for part in with_bugs(out, plan):
        result, _ = usable(out, files, part, ids)
        for finding in result["findings"]:
            if not needs_review(finding, result):
                left += 1
                continue
            places = [
                {key: item[key] for key in ("file", "lines", "search", "where") if key in item}
                for item in finding["evidence"]
            ]
            claims.append({"id": finding["id"], "claim": finding["claim"], "evidence": places})
    if not claims:
        return {"task": None, "claims": 0, "only_quote_checked": left}
    task = {
        **where_files_are(files),
        "language": plan["language"],
        "claims": claims,
        "write_result_to": str(out / "review" / "review.json"),
    }
    write_json(out / "tasks" / "review.json", task)
    return {"task": str(out / "tasks" / "review.json"), "claims": len(claims), "only_quote_checked": left}


def effective_answer(sign: str, answer: str, statuses: list[str]) -> str:
    if not is_bad(sign, answer) or HOLDS & set(statuses):
        return answer
    if "unproven" in statuses or "not reviewed" in statuses or not statuses:
        return "cannot tell"
    return "yes" if sign[4] == "A" else "no"
