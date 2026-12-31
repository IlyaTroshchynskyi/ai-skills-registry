"""Say what is already done well: topics derived from the answers, and what the assessors named beside them."""

from __future__ import annotations

import re

from assess.constants import HOLDS, REFERENCES, Json
from assess.parts import Files, place_of, under

SIGNS = r"`[A-Z]{3}-[SANM]\d`(?:, `[A-Z]{3}-[SANM]\d`)*"
TOPIC_ROW = re.compile(rf"^\| \*\*([^*|]+)\*\* \| ({SIGNS}) \| ({SIGNS}) \|$", re.MULTILINE)
GOOD, GOOD_EXCEPT = "good", "good, except"
MOST_STRENGTHS = 3
MOST_PLACES = 3


def topics() -> dict[str, tuple[list[str], list[str]]]:
    """Read the topics with their main signs and the signs nearby. The rules hold the only copy."""
    text = (REFERENCES / "verdict-rules.md").read_text(encoding="utf-8")
    names = lambda cell: re.findall(r"[A-Z]{3}-[SANM]\d", cell)
    return {topic: (names(main), names(near)) for topic, main, near in TOPIC_ROW.findall(text)}


def place_exists(files: Files, text: str) -> bool:
    name, span = place_of(files, text)
    if span:
        count = files.entries.get(name, {}).get("lines")
        return bool(files.path(name)) and 1 <= span[0] <= span[1] <= max(count or span[1], 1)
    return not files.path(name) and any(under(entry, [name]) for entry in files.entries)


def praise_errors(files: Files, result: Json) -> list[str]:
    """Praise needs a place as a defect does. Otherwise anybody could write that the code is clean."""
    errors = []
    main = {sign for signs, _ in topics().values() for sign in signs}
    for sign, item in (result.get("signs") or {}).items():
        if sign in main and item.get("answer") == "yes":
            places = item.get("evidence") or []
            if not places:
                errors.append(f"{sign}: 'yes' needs evidence here, a note is not enough")
            errors += [f"{sign}: no such place: {text}" for text in places if not place_exists(files, text)]
    strengths = result.get("strengths") or []
    if len(strengths) > MOST_STRENGTHS:
        errors.append(f"strengths: at most {MOST_STRENGTHS}, not {len(strengths)}")
    for number, item in enumerate(strengths, 1):
        errors += [f"strengths, item {number}: {text}" for text in strength_errors(files, item)]
    return errors


def strength_errors(files: Files, item: Json) -> list[str]:
    absent = [key for key in ("claim", "gives", "evidence") if not item.get(key)]
    lost = [text for text in item.get("evidence") or [] if not place_exists(files, text)]
    return [f"no '{key}'" for key in absent] + [f"no such place: {text}" for text in lost]


def sound_strengths(files: Files, result: Json) -> list[Json]:
    return [item for item in result.get("strengths") or [] if not strength_errors(files, item)][:MOST_STRENGTHS]


def done_well(files: Files, components: list[Json], findings: list[Json]) -> Json:
    """Give a verdict to every topic, by the rules under "What is already done well"."""
    listed, left = [], []
    # A merged finding is still a defect of its own signs: only its text lives on in the other one.
    held = [finding for finding in findings if finding["status"] in {*HOLDS, "merged"}]
    name = lambda finding: finding.get("merged_into") or finding["id"]
    for topic, (main, near) in topics().items():
        answers = [(sign, part["signs"][sign]) for part in components for sign in main if sign in part["signs"]]
        fine = [item for _, item in answers if item["answer"] == "yes"]
        # After a rejected finding the note and the place still describe the supposed defect: they praise nothing.
        good = [item for item in fine if "before_review" not in item]
        behind = [finding for finding in held if {*main, *near} & set(finding["signs"])]
        against = [sign for sign, item in answers if item["answer"] in {"no", "cannot tell"}]
        against += [
            sign
            for part in components
            for sign in [*main, *near]
            if sign[4] == "M" and part["signs"].get(sign, {}).get("answer") == "yes"
        ]
        against += [name(finding) for finding in behind if finding["severity"] in {"critical", "high"}]
        places = [text for item in good for text in item.get("evidence") or [] if place_exists(files, text)]
        if against or not places:
            why = "no place in the code" if fine else "does not apply, or was not assessed"
            left.append({"topic": topic, "because": list(dict.fromkeys(against)) or [why]})
            continue
        exceptions = list(dict.fromkeys(name(finding) for finding in behind if finding["severity"] == "medium"))
        listed.append(
            {
                "topic": topic,
                "verdict": GOOD_EXCEPT if exceptions else GOOD,
                "except": exceptions,
                "places": list(dict.fromkeys(places))[:MOST_PLACES],
                "notes": [item["note"] for item in good if item.get("note")],
            }
        )
    return {"topics": listed, "not_listed": left}
