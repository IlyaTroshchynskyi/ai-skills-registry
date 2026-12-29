"""Derive levels from the answers, and verdicts from levels and findings, by the rules of verdict-rules.md."""

from __future__ import annotations

from collections.abc import Iterable

from assess.constants import (
    BLOCKERS,
    CAUSES,
    CONFIDENCES,
    DECIDING,
    HOLDS,
    INFRA_ID,
    LEVELS,
    NO_DATA,
    NOT_APPLICABLE,
    NOT_FOUND,
    NOT_RUN,
    PROJECT_ID,
    TOP_SIGNS,
    Json,
)
from assess.parts import line_range


def level(signs: dict[str, Json], code: str) -> Json:
    mine = {sign: item for sign, item in signs.items() if sign.startswith(code)}
    having = lambda letters, answer: [
        sign for sign, item in mine.items() if sign[4] in letters and item["answer"] == answer
    ]
    open_signs = having("SANM", "cannot tell")
    if all(item["answer"] == "n/a" for item in mine.values()):
        return {"result": NOT_APPLICABLE, "because": [], "open": []}
    if having("M", "yes"):
        return {
            "result": LEVELS["M"],
            "because": having("M", "yes") + having("N", "yes") + having("A", "no"),
            "open": open_signs,
        }
    if having("N", "yes") or having("A", "no"):
        return {"result": LEVELS["N"], "because": having("N", "yes") + having("A", "no"), "open": open_signs}
    unanswered = having("A", "cannot tell")
    if unanswered:
        absent = all(mine[sign].get("reason") == "not found" for sign in unanswered)
        return {"result": NOT_FOUND if absent else NO_DATA, "because": unanswered, "open": open_signs}
    strong = [sign for sign in mine if sign[4] == "S"]
    if all(mine[sign]["answer"] in {"yes", "n/a"} for sign in strong):
        return {"result": LEVELS["S"], "because": [], "open": open_signs}
    return {
        "result": LEVELS["A"],
        "because": [sign for sign in strong if mine[sign]["answer"] == "no"],
        "open": open_signs,
    }


def lowest(values: Iterable[str]) -> str:
    return max(values, key=CONFIDENCES.index, default="medium")


def agents_note(levels: dict[str, Json], signs: dict[str, Json]) -> Json:
    main = {code: levels[code]["result"] for code in ("BLD", "TST", "ARC") if code in levels}
    fine = {LEVELS["S"], LEVELS["A"], NOT_APPLICABLE}
    is_answer = lambda sign, answer: signs.get(sign, {}).get("answer") == answer
    hidden = [sign for sign in ("ARC-N3", "CFG-N2") if is_answer(sign, "yes")] + ["DAT-A2"] * is_answer("DAT-A2", "no")
    if main and all(value in fine for value in main.values()):
        return {"answer": "ready", "because": []}
    missing = [code for code in ("TST", "ARC") if main.get(code) == LEVELS["M"]]
    if missing or (hidden and is_answer("TST-A1", "no")):
        return {"answer": "needs close human control", "because": missing or [*hidden, "TST-A1"]}
    if not main or any(value in {NO_DATA, NOT_FOUND} for value in main.values()):
        return {"answer": NO_DATA, "because": [code for code, value in main.items() if value in {NO_DATA, NOT_FOUND}]}
    return {"answer": "ready after preparation", "because": [code for code, value in main.items() if value not in fine]}


def broken_criteria(levels: dict[str, Json]) -> list[str]:
    """Return the criteria whose level alone rules out `keep`."""
    missing = [code for code, item in levels.items() if item["result"] == LEVELS["M"]]
    weak = [code for code in DECIDING if levels.get(code, {}).get("result") == LEVELS["N"]]
    return [*missing, *weak]


def component_verdict(
    part: Json, result: Json, levels: dict[str, Json], findings: list[Json], unread: list[str]
) -> Json:
    confirmed = [finding for finding in findings if finding["status"] in HOLDS]
    serious = [finding for finding in confirmed if finding["severity"] in {"critical", "high"}]
    gaps = [gap for gap in result.get("gaps") or [] if gap.get("could_change_verdict")]
    record: Json = {"gaps": [gap["what"] for gap in result.get("gaps") or []], "conditions": []}
    if not result.get("signs"):
        return {**record, "verdict": NO_DATA, "confidence": None, "because": ["no usable result of the assessor"]}
    case = result.get("rewrite_case") or {}
    causes = case.get("findings") or []
    proven = case.get("cause") in CAUSES and any(finding["id"] in causes for finding in confirmed)
    if proven:
        # A blocker is closed only if the assessor said so.
        blockers = case.get("blockers") or {}
        opened = sorted(name for name in BLOCKERS if (blockers.get(name) or {}).get("open") is not False)
        if case["cause"] == "R1" and not case.get("requirement"):
            opened.append("B7")
        reasons = [finding["id"] for finding in confirmed if finding["id"] in causes]
        if not opened and not unread:
            return {
                **record,
                "verdict": "rewrite",
                "subtype": case.get("subtype"),
                "cause": case["cause"],
                "because": reasons,
                "confidence": lowest(finding["confidence"] for finding in confirmed if finding["id"] in reasons),
            }
        record |= {"rewrite_candidate": True, "cause": case["cause"], "open_blockers": opened}
        if case["cause"] == "R3":
            return {**record, "verdict": NO_DATA, "confidence": None, "because": reasons}
        if opened:
            behind = {one["id"]: one["confidence"] for one in confirmed if one["id"] in reasons or one in serious}
            return {**record, "verdict": "rework", "because": list(behind), "confidence": lowest(behind.values())}
    if serious:
        return {
            **record,
            "verdict": "rework",
            "because": [finding["id"] for finding in serious],
            "confidence": lowest(finding["confidence"] for finding in serious),
        }
    broken = broken_criteria(levels)
    if broken:
        return {**record, "verdict": "rework", "because": broken, "confidence": "medium"}
    if unread or gaps:
        return {
            **record,
            "verdict": NO_DATA,
            "confidence": None,
            "because": [f"not read in full: {name}" for name in unread] + [gap["what"] for gap in gaps],
        }
    unknown = [code for code in DECIDING if levels.get(code, {}).get("result") in {NO_DATA, NOT_FOUND}]
    unchecked = [
        finding["id"]
        for finding in findings
        if finding["severity"] in {"critical", "high"} and finding["status"] in {"not reviewed", "unproven"}
    ]
    conditions = [
        NOT_RUN,
        *(f"{code} is confirmed" for code in unknown),
        *(f"{name}, which nobody has confirmed, turns out to be wrong" for name in unchecked),
    ]
    return {**record, "verdict": "keep", "confidence": "medium", "because": [], "conditions": conditions}


def overlap(one: Json, two: Json) -> bool:
    for left in one["evidence"]:
        for right in two["evidence"]:
            if left.get("file") and left.get("file") == right.get("file"):
                a, b = line_range(left["lines"]), line_range(right["lines"])
                if a and b and a[0] <= b[1] and b[0] <= a[1]:
                    return True
    return False


def possible_duplicates(findings: list[Json]) -> list[list[str]]:
    kept = [finding for finding in findings if finding["status"] in HOLDS]
    source = lambda finding: str(finding["id"]).rsplit("-", 1)[0]
    return [
        [one["id"], two["id"]]
        for index, one in enumerate(kept)
        for two in kept[index + 1 :]
        if source(one) != source(two) and overlap(one, two)
    ]


def system_verdict(plan: Json, components: list[Json], findings: list[Json], decisions: Json) -> Json:
    stopped = [item["id"] for item in components if (item.get("licence") or {}).get("outcome") == "stop"]
    main = {part["id"] for part in plan["components"] if part.get("on_main_path", True)}
    verdicts = {
        item["id"]: item["verdict"]["verdict"]
        for item in components
        if item["id"] in main or (item["id"] in {INFRA_ID, PROJECT_ID} and item["verdict"]["verdict"] == "rework")
    }
    top = [
        finding["id"]
        for finding in findings
        if finding["status"] in HOLDS and TOP_SIGNS & set(finding.get("signs") or [])
    ]
    causes: dict[str, list[str]] = {}
    for item in components:
        if item["verdict"].get("cause"):
            causes.setdefault(item["verdict"]["cause"], []).append(item["id"])
    shared = {cause: names for cause, names in causes.items() if len(names) > 1}
    if verdicts and all(value == NO_DATA for value in verdicts.values()):
        verdict = NO_DATA
    elif verdicts and all(value == "keep" for value in verdicts.values()) and not top and not stopped:
        verdict = "keep"
    else:
        verdict = "rework"
    conditions = [f"{item['id']}: {text}" for item in components for text in item["verdict"].get("conditions") or []]
    record = {
        "verdict": verdict,
        "by_rule": verdict,
        "conditions": conditions if verdict == "keep" else [],
        "on_main_path": verdicts,
        "top_facts": top,
        "licence_stop": stopped,
        "shared_structural_causes": shared,
    }
    changed = decisions.get("system")
    if changed and changed.get("verdict") in {"rewrite", NO_DATA} and changed.get("reason"):
        record |= {"verdict": changed["verdict"], "reason": changed["reason"]}
    return record
