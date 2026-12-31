"""Check the format of what an agent wrote: findings, evidence, the change, answers to signs and a case for a rewrite."""

from __future__ import annotations

import re

from assess.constants import (
    ANSWERS,
    BLOCKERS,
    BREAKS,
    BUGS_ID,
    CAUSES,
    CONFIDENCES,
    EDITS,
    EVALUATION,
    FINDING_FIELDS,
    GUARDS,
    KINDS,
    MASKED,
    NOT_FOR_BUGS,
    SECRET_SIGNS,
    SEVERITIES,
    TIMES,
    Json,
)
from assess.masking import values_in
from assess.parts import Files, expected_signs, line_range, place_of
from assess.strengths import place_exists


def squeeze(text: str) -> str:
    return " ".join(text.split())


def evidence_errors(files: Files, finding: Json) -> list[str]:
    errors = []
    items = finding.get("evidence") or []
    if not items:
        return ["no evidence"]
    secret = bool(SECRET_SIGNS & set(finding.get("signs") or []))
    for item in items:
        if "search" in item:
            if not all(item.get(key) for key in ("search", "where", "result")):
                errors.append("a search needs 'search', 'where' and 'result'")
            continue
        path = files.path(str(item.get("file") or ""))
        span = line_range(item.get("lines"))
        if not path:
            errors.append(f"no such file: {item.get('file')}")
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        if not span or not 1 <= span[0] <= span[1] <= max(len(lines), 1):
            errors.append(f"{item['file']} has {len(lines)} lines, not {item.get('lines')}")
            continue
        quote = squeeze(str(item.get("quote") or ""))
        if quote == MASKED:
            continue
        if secret and any(value in quote for line in lines[span[0] - 1 : span[1]] for value in values_in(line)):
            errors.append(f"{item['file']}:{item['lines']}: the quote of a secret must be {MASKED}")
        elif not quote:
            errors.append(f"{item['file']}:{item['lines']}: no quote")
        elif not all(
            squeeze(piece) in squeeze("\n".join(lines[span[0] - 1 : span[1]]))
            for piece in re.split(r"\.\.\.|…|\[masked\]", quote)
        ):
            where = [
                number
                for number, line in enumerate(lines, 1)
                if squeeze(line) and squeeze(line) in quote or quote in squeeze(line)
            ]
            errors.append(
                f"{item['file']}:{item['lines']}: the quote is not in these lines"
                + (f", see {where[:3]}" if where else "")
            )
    return errors


def finding_errors(files: Files, part: Json, finding: Json, known: set[str], parts: set[str]) -> list[str]:
    bug = part["id"] == BUGS_ID
    needed = [name for name in FINDING_FIELDS if not (bug and name in NOT_FOR_BUGS)]
    errors = [f"no field {name}" for name in needed if not finding.get(name)]
    if errors:
        return errors
    if bug and finding["component"] not in parts:
        errors.append(f"component must be one of {sorted(parts)}")
    if not bug and finding["component"] != part["id"]:
        errors.append(f"component must be {part['id']}")
    if not str(finding["id"]).startswith(part["prefix"] + "-"):
        errors.append(f"the id must start with {part['prefix']}-")
    signs = [] if bug else finding["signs"]
    strange = [sign for sign in signs if sign not in known]
    if strange:
        errors.append(f"signs that are not in the task: {strange}")
    if not bug and finding["criterion"] not in {sign[:3] for sign in signs}:
        errors.append("the criterion is not that of any of its signs")
    if not bug and finding["kind"] not in KINDS:
        errors.append(f"'kind' must be one of {sorted(KINDS)}")
    if finding["severity"] not in SEVERITIES or finding["confidence"] not in CONFIDENCES:
        errors.append("unknown severity or confidence")
    if finding["confidence"] == "low" and (
        finding["severity"] in {"critical", "high"} or any("-M" in sign for sign in signs)
    ):
        errors.append("low confidence cannot support critical, high or Missing")
    if finding.get("when") and finding["when"] not in TIMES:
        errors.append(f"'when' must be one of {sorted(TIMES)}")
    return errors + change_errors(files, finding["change"]) + evidence_errors(files, finding)


def change_errors(files: Files, change: Json) -> list[str]:
    errors = []
    if change.get("edit") not in EDITS or change.get("tests") not in GUARDS:
        errors.append(f"change: 'edit' must be one of {sorted(EDITS)}, 'tests' one of {sorted(GUARDS)}")
    if set(change.get("breaks") or []) - BREAKS:
        errors.append(f"change: 'breaks' may hold only {sorted(BREAKS)}")
    new = change.get("new_files") or 0
    if not isinstance(new, int) or new < 0:
        errors.append("change: 'new_files' is the number of new files, not their names")
    lost = []
    for text in change.get("files") or []:
        name, span = place_of(files, text)
        count = files.entries.get(name, {}).get("lines")
        if not files.path(name):
            lost += [] if not span and files.inside(name) else [text]
        elif span and count is not None and not 1 <= span[0] <= span[1] <= max(count, 1):
            errors.append(f"change: {name} has {count} lines, not {span[0]}-{span[1]}")
        elif not span and count and change.get("edit") == "lines":
            errors.append(f"change: name the lines that change, such as {name}:12-18, or use 'edit': 'structure'")
    if lost:
        errors.append(f"change: no such files: {lost}; count files that do not exist yet in the number 'new_files'")
    if not change.get("files") and not change.get("new_files"):
        errors.append("change: name the files that have to change")
    return errors


def is_bad(sign: str, answer: str | None) -> bool:
    return (sign[4] in "NM" and answer == "yes") or (sign[4] == "A" and answer == "no")


def lacks_place(files: Files, sign: str, item: Json) -> bool:
    """Tell whether an answer leaves open if a model is evaluated, but names no file that points to another place."""
    if sign[:3] != EVALUATION or sign[4] not in "AM" or item.get("answer") != "cannot tell":
        return False
    is_line = lambda text: bool(files.path(place_of(files, text)[0])) and place_exists(files, text)
    return not any(is_line(text) for text in item.get("evidence") or [])


def sign_errors(files: Files, part: Json, result: Json, others: set[str]) -> list[str]:
    answers = result.get("signs") or {}
    expected = expected_signs(part)
    errors = [f"{sign}: no answer" for sign in expected if sign not in answers]
    errors += [f"{sign}: not in the task" for sign in answers if sign not in expected]
    cited = {sign for finding in result.get("findings") or [] for sign in finding.get("signs") or []}
    for sign, item in answers.items():
        answer = item.get("answer")
        bad = is_bad(sign, answer)
        if answer not in ANSWERS:
            errors.append(f"{sign}: the answer must be one of {sorted(ANSWERS)}")
        elif item.get("owner") and item["owner"] not in others:
            errors.append(f"{sign}: the owner must be one of {sorted(others)}")
        elif bad and item.get("owner") and not (item.get("note") and item.get("evidence")):
            errors.append(f"{sign}: an answer with an owner needs a note and evidence")
        elif bad and sign not in cited and not item.get("owner"):
            errors.append(f"{sign}: '{answer}' needs a finding that names this sign, or an owner")
        elif answer in {"cannot tell", "n/a"} and not item.get("note"):
            errors.append(f"{sign}: '{answer}' needs a note")
        elif lacks_place(files, sign, item):
            errors.append(
                f"{sign}: 'cannot tell' needs the file and the line that name another place where the answers are "
                "evaluated, as evidence. If the search found nothing, they are not evaluated"
            )
        elif answer == "yes" and sign[4] in "SA" and not (item.get("evidence") or item.get("note")):
            errors.append(f"{sign}: 'yes' needs evidence or a note")
        if sign in cited and not bad and not (sign[4] == "S" and answer == "no"):
            errors.append(f"{sign}: a finding names this sign, but the answer is '{answer}'")
    return errors


def rewrite_errors(result: Json) -> list[str]:
    case = result.get("rewrite_case")
    if not case:
        return []
    errors = []
    if case.get("cause") not in CAUSES:
        errors.append(f"rewrite_case: the cause must be one of {sorted(CAUSES)}")
    if not set(case.get("findings") or []) & {finding.get("id") for finding in result.get("findings") or []}:
        errors.append("rewrite_case: it needs a finding of this file")
    absent = BLOCKERS - (case.get("blockers") or {}).keys()
    if absent:
        errors.append(f"rewrite_case: say open or closed for {sorted(absent)}")
    return errors
