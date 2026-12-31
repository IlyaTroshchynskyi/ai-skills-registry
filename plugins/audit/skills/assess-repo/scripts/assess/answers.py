"""Read what the agents wrote. A model may use a wrong type, so values are wrapped and the checks can name them."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from common.results import read_json

from assess.constants import Json


def items(value: Any) -> list[Any]:
    return value if isinstance(value, list) else [] if value is None else [value]


def texts(value: Any) -> list[str]:
    return [str(item) for item in items(value)]


def wrapped(value: Any, key: str) -> Json:
    return value if isinstance(value, dict) else {key: str(value)}


def read_result(out: Path, name: str) -> Json | None:
    try:
        result = read_json(out / "agents" / f"{name}.json")
    except (OSError, ValueError):
        return None
    return well_formed(result) if isinstance(result, dict) else None


def well_formed(result: Json) -> Json:
    signs, case, licence = result.get("signs"), result.get("rewrite_case"), result.get("licence")
    return {
        **result,
        "signs": {sign: answer(item) for sign, item in signs.items()} if isinstance(signs, dict) else {},
        "findings": [finding(item) for item in items(result.get("findings")) if isinstance(item, dict)],
        "gaps": [wrapped(item, "what") for item in items(result.get("gaps"))],
        "noticed": [wrapped(item, "what") for item in items(result.get("noticed"))],
        "strengths": [answer(wrapped(item, "claim")) for item in items(result.get("strengths"))],
        "files_read": texts(result.get("files_read")),
        "rewrite_case": rewrite_case(case) if isinstance(case, dict) else None,
        "licence": wrapped(licence, "note") if licence else None,
    }


def answer(value: Any) -> Json:
    found = wrapped(value, "answer")
    return {**found, "evidence": texts(found["evidence"])} if "evidence" in found else found


def finding(value: Json) -> Json:
    change = value.get("change")
    if isinstance(change, dict):
        change = {**change, **{key: texts(change[key]) for key in ("files", "breaks") if key in change}}
    return {
        **value,
        "signs": texts(value.get("signs")),
        "evidence": [wrapped(item, "file") for item in items(value.get("evidence"))],
        "change": change if isinstance(change, dict) else None,
    }


def rewrite_case(value: Json) -> Json:
    blockers = value.get("blockers")
    kept = (
        {name: item for name, item in blockers.items() if isinstance(item, dict)} if isinstance(blockers, dict) else {}
    )
    return {**value, "findings": texts(value.get("findings")), "blockers": kept}


def reviews(out: Path) -> tuple[dict[str, Json], list[str]]:
    """Return the answers of the reviewer by finding, and the files that could not be read."""
    answers: dict[str, Json] = {}
    broken: list[str] = []
    for path in sorted((out / "review").glob("*.json")):
        try:
            found = [item for item in items(read_json(path)) if isinstance(item, dict) and item.get("id")]
        except (OSError, ValueError):
            found = []
        if not found:
            broken.append(path.name)
        answers |= {str(item["id"]): item for item in found}
    return answers, broken
