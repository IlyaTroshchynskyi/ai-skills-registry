"""Decide which findings may be merged. A merge removes a repetition, and it must never improve a verdict."""

from __future__ import annotations

from assess.constants import BUGS_PREFIX, DECIDING, HOLDS, SEVERITIES, TOP_SIGNS, Json


def is_bug(finding: Json) -> bool:
    """Tell whether a finding comes from the separate search for bugs, which decides nothing."""
    return str(finding.get("id")).startswith(BUGS_PREFIX + "-")


def decisive(finding: Json) -> set[str]:
    """Return the signs of a finding that alone can rule out `keep`, whatever its severity is."""
    signs = finding.get("signs") or []
    return {sign for sign in signs if sign in TOP_SIGNS or sign[:3] in DECIDING or sign[4] == "M"}


def accepted_merges(
    asked: dict[str, str], plan: Json, results: dict[str, Json], findings: list[Json]
) -> tuple[dict[str, str], dict[str, str]]:
    """Return the merges to carry out, and for each of the others the reason why it was ignored."""
    holds = {finding["id"]: finding for finding in findings if finding["status"] in HOLDS}
    aside = {part["id"] for part in plan["components"] if not part.get("on_main_path", True)}
    cases = {name for result in results.values() for name in (result.get("rewrite_case") or {}).get("findings") or []}

    def objection(name: str, target: str) -> str | None:
        if name not in holds or target not in holds or name == target:
            return "both findings have to hold"
        one, other = holds[name], holds[target]
        lost = sorted(decisive(one) - set(other.get("signs") or []))
        reasons = {
            f"{target} is to be merged itself": target in asked,
            "a case for a rewrite rests on it": name in cases,
            f"{target} is a bug, and bugs decide nothing": is_bug(other) and not is_bug(one),
            f"it is more severe than {target}": SEVERITIES.index(one["severity"]) < SEVERITIES.index(other["severity"]),
            f"{target} lies outside of the main scenario": other["component"] in aside
            and one["component"] not in aside,
            f"{target} does not name {', '.join(lost)}, which can decide a verdict": bool(lost),
        }
        return next((reason for reason, applies in reasons.items() if applies), None)

    ignored = {name: reason for name, target in asked.items() if (reason := objection(name, target))}
    return {name: target for name, target in asked.items() if name not in ignored}, ignored
