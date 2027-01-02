"""What is wrong with the design. Every check returns messages for the agent, all problems at once."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from model.sheet import (
    ASSUMPTION, CHOICE, FormulaError, evaluate_sheet, is_number, list_names, list_numbers, list_price_names,
    parse_formula)
from model.wording import CURRENCIES, INLINE

QUESTIONS = range(1, 13)
MAX_PARTS = 15
MAX_LABEL = 40
NAME = re.compile(r"[a-z][a-z0-9_]*")
VALUE_SOURCE = re.compile(r"answer ([1-9]|1[0-2])|https?://\S+")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
RESERVED = {"end", "graph", "subgraph", "style", "class", "click", "default", "the_system"}
KINDS = ("service", "store", "queue")
DECISIONS = ("take", "partly", "reject", "try_first")
RULES = ("at most", "at least")
FIELDS = {"title": str, "answers": list, "sections": list, "values": dict, "prices": dict, "key_values": list,
          "budget": list, "goals": list, "choices": list, "system": dict}
DECISION_HEADINGS = ("## Context", "## Options considered", "## Decision", "## Consequences")
# Numbers that only change units or count days: every other number in a formula is a guess or a limit.
CONVERSIONS = {0, 1, 7, 12, 24, 30, 52, 60, 168, 365, 730, 1000, 1024, 3600, 86400, 1e6, 1e9}
ANSWER = re.compile(r"answer (\d+)")
TYPED_PRICE = re.compile(r"[$€£]\s?\d|\d\s?[$€£]")


def has_text(field: Any) -> bool:
    return isinstance(field, str) and bool(field.strip())


def list_missing(name: str, entry: dict[str, Any], *fields: str) -> list[str]:
    return [f"{name}: {field} is missing." for field in fields if not has_text(entry.get(field))]


def check_shape(design: Any) -> list[str]:
    """The types that the other checks and the builders rely on."""
    if not isinstance(design, dict):
        return ["design.json has to be an object."]
    problems = [f"{field} has to be {'an object' if kind is dict else 'text' if kind is str else 'a list'}."
                for field, kind in FIELDS.items() if not isinstance(design.get(field), kind)]
    for field in ("values", "prices"):
        entries = design.get(field)
        problems += [f"{field}.{name} has to be an object." for name, entry in
                     (entries.items() if isinstance(entries, dict) else ()) if not isinstance(entry, dict)]
    for field in ("answers", "sections", "goals", "choices", "extra_diagrams"):
        entries = design.get(field, [])
        if isinstance(entries, list) and not all(isinstance(entry, dict) for entry in entries):
            problems.append(f"{field} has to be a list of objects.")
    return problems


def check_prices(design: dict[str, Any]) -> list[str]:
    problems = []
    for name, price in design["prices"].items():
        where = f"Price {name}"
        problems += list_missing(where, price, "label", "unit", "source", "date")
        if price.get("currency") not in CURRENCIES:
            problems.append(f"{where}: currency has to be one of {', '.join(CURRENCIES)}.")
        tiers = price.get("tiers")
        is_list = isinstance(tiers, list) and tiers and all(isinstance(tier, list) and len(tier) == 2 for tier in tiers)
        if not is_list or not all(is_number(tier[1]) for tier in tiers):
            problems.append(f"{where}: tiers has to be a list of [upper limit or null, price of one unit].")
            continue
        limits = [tier[0] for tier in tiers]
        is_growing = all(is_number(limit) for limit in limits[:-1]) and limits[:-1] == sorted(set(limits[:-1]))
        if limits[-1] is not None or not is_growing:
            problems.append(f"{where}: the limits have to grow and the last one has to be null.")
        if not re.match(r"https?://", str(price.get("source"))) or not DATE.fullmatch(str(price.get("date"))):
            problems.append(f"{where}: needs the address of its source and a date such as 2027-01-31.")
    return problems


def is_only_a_number(formula: str) -> bool:
    """300000 is a number in disguise, 24 * 365 / 12 is a conversion. evaluate_sheet explains a broken formula."""
    try:
        node = parse_formula(formula)
        has_names = bool(list_names(node) | list_price_names(node))
    except FormulaError:
        return False
    return not has_names and (isinstance(node, ast.Constant) or bool(list_numbers(node) - CONVERSIONS))


def check_currencies(design: dict[str, Any]) -> list[str]:
    """Dollars do not become euros by another sign: that takes a rate, a value with a unit such as €/$."""
    problems = []
    for name, entry in design["values"].items():
        currency = entry.get("unit")
        if currency not in CURRENCIES or not has_text(entry.get("formula")):
            continue
        try:
            node = parse_formula(entry["formula"])
            units = {str(design["values"].get(used, {}).get("unit")) for used in list_names(node)}
            units |= {str(design["prices"].get(used, {}).get("currency")) for used in list_price_names(node)}
        except FormulaError:
            continue
        rates = [unit for unit in units if currency in unit and unit != currency]
        problems += [f"Value {name}: mixes {other} into {currency}. Multiply by a rate: a value with the unit "
                     f"{currency}/{other} and a source." for other in CURRENCIES
                     if other in units - {currency} and not any(other in rate for rate in rates)]
    return problems


def check_values(design: dict[str, Any]) -> list[str]:
    """Shape of the sheet. A number without a source is the mistake this skill exists to prevent."""
    problems = []
    sections = {section.get("id") for section in design["sections"]}
    for name, entry in design["values"].items():
        where = f"Value {name}"
        if not NAME.fullmatch(name):
            problems.append(f"{where}: a name has small Latin letters, digits and underscores.")
        problems += list_missing(where, entry, "label")
        if entry.get("section") not in sections:
            problems.append(f"{where}: section {entry.get('section')} is not in sections.")
        if "formula" in entry:
            if "value" in entry or not has_text(entry["formula"]):
                problems.append(f"{where}: needs a formula or a value, not both.")
            elif is_only_a_number(entry["formula"]):
                problems.append(f"{where}: this formula is only a number: write it as value with a source.")
        elif entry.get("source") == ASSUMPTION:
            problems += list_missing(where, entry, "check")
        elif entry.get("source") == CHOICE:
            problems += list_missing(where, entry, "why")
        elif entry.get("value") is not None and not VALUE_SOURCE.fullmatch(str(entry.get("source"))):
            problems.append(f'{where}: source has to be "answer 1" to "answer 12", "{ASSUMPTION}", '
                            f'"{CHOICE}" or an address.')
    for field in ("key_values", "budget"):
        unknown = [str(name) for name in design[field] if name not in design["values"]]
        problems += [f"{field}: there is no value {name}." for name in unknown]
    for goal in design["goals"]:
        where = f"Goal {goal.get('label')}"
        sides = ("limit",) if has_text(goal.get("proof")) and "actual" not in goal else ("actual", "limit")
        problems += list_missing(where, goal, "label", *sides)
        unknown = [str(goal[side]) for side in sides if has_text(goal.get(side)) and goal[side] not in design["values"]]
        problems += [f"{where}: there is no value {name}." for name in unknown]
        units = {str(design["values"][goal[side]].get("unit", "")) for side in sides
                 if has_text(goal.get(side)) and goal[side] in design["values"]}
        if len(units) > 1:
            problems.append(f"{where}: the two sides have different units: {', '.join(sorted(units))}.")
        if goal.get("rule") not in RULES:
            problems.append(f'{where}: rule has to be "at most" or "at least".')
    return problems


def check_sheet_shape(design: Any) -> list[str]:
    """Enough to evaluate the sheet while the answers are still coming in."""
    return check_shape(design) or check_prices(design) + check_values(design) + check_currencies(design)


def check_answers(design: dict[str, Any]) -> list[str]:
    problems = []
    for answer in design["answers"]:
        where = f"Answer {answer.get('question')}"
        problems += list_missing(where, answer, "topic", "answer")
        if answer.get("source") not in ("user", "description", ASSUMPTION):
            problems.append(f'{where}: source has to be "user", "description" or "{ASSUMPTION}".')
        elif answer["source"] == ASSUMPTION:
            problems += list_missing(where, answer, "check")
    told = {answer.get("question") for answer in design["answers"] if answer.get("source") in ("user", "description")}
    for name, entry in design["values"].items():
        number = ANSWER.fullmatch(str(entry.get("source")))
        if number and "formula" not in entry and int(number[1]) in QUESTIONS and int(number[1]) not in told:
            problems.append(f"Value {name}: answer {number[1]} is a guess, so this is an assumption with check too.")
    open_questions = sorted(set(QUESTIONS) - {answer.get("question") for answer in design["answers"]})
    if open_questions:
        problems.append(f"Questions without an answer: {', '.join(map(str, open_questions))}.")
    return problems


def check_filled(design: dict[str, Any]) -> list[str]:
    """Without these a document has a heading and nothing under it. A small system may have no `decisions`."""
    empty = [field for field in ("key_values", "budget", "goals", "choices") if not design[field]]
    return [f"{field} is empty." for field in ([] if has_text(design["title"]) else ["title"]) + empty]


def check_choices(design: dict[str, Any]) -> list[str]:
    problems = []
    for choice in design["choices"]:
        problems += list_missing(f"Choice {choice.get('need')}", choice, "need", "option", "why")
        if choice.get("decision") not in DECISIONS:
            problems.append(f"Choice {choice.get('need')}: decision has to be one of {', '.join(DECISIONS)}.")
    return problems


def check_system_shape(system: dict[str, Any]) -> list[str]:
    problems = list_missing("System", system, "name", "does")
    for field in ("people", "parts", "links", "external"):
        entries = system.get(field, [] if field == "external" else None)
        if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
            problems.append(f"system.{field} has to be a list of objects.")
    deployment = system.get("deployment")
    if not isinstance(deployment, dict):
        return [*problems, "system.deployment has to be an object with places, placed and links."]
    return problems + [f"system.deployment.{field} has to be a list of objects."
                       for field in ("places", "placed", "links")
                       if not isinstance(deployment.get(field), list)
                       or not all(isinstance(entry, dict) for entry in deployment[field])]


def check_ids(entries: list[dict[str, Any]], what: str) -> list[str]:
    ids = [str(entry.get("id")) for entry in entries]
    problems = [f"{what} {name}: an id has small Latin letters, digits and underscores, and is no Mermaid word."
                for name in ids if not NAME.fullmatch(name) or name in RESERVED]
    return problems + [f"{what} {name}: the id is used twice." for name in sorted({i for i in ids if ids.count(i) > 1})]


def check_system(system: dict[str, Any]) -> list[str]:
    people, parts, externals = system["people"], system["parts"], system.get("external", [])
    problems = check_ids([*people, *parts, *externals], "Element")
    for entry in people:
        problems += list_missing(f"Element {entry.get('id')}", entry, "name", "does")
    for entry in externals:
        problems += list_missing(f"Element {entry.get('id')}", entry, "name", "technology", "does")
    for part in parts:
        where = f"Part {part.get('id')}"
        problems += list_missing(where, part, "name", "technology", "does")
        if part.get("kind") not in KINDS:
            problems.append(f"{where}: kind has to be one of {', '.join(KINDS)}.")
        if not isinstance(part.get("ready_made"), bool):
            problems.append(f"{where}: ready_made has to be true or false.")
        elif not part["ready_made"]:
            problems += list_missing(f"{where} is built by the team", part, "why")
    known = {entry.get("id") for entry in [*people, *parts, *externals]}
    ends = set()
    for link in system["links"]:
        where = f"Link {link.get('from')} to {link.get('to')}"
        problems += list_missing(where, link, "what")
        problems += [f"{where}: there is no {end}." for end in (link.get("from"), link.get("to")) if end not in known]
        ends |= {link.get("from"), link.get("to")}
    problems += [f"{name} has no link: connect it or remove it." for name in sorted(map(str, known - ends))]
    return problems


def check_deployment(system: dict[str, Any]) -> list[str]:
    deployment = system["deployment"]
    places, placed = deployment["places"], deployment["placed"]
    problems = check_ids(places, "Place") + [p for place in places
                                             for p in list_missing(f"Place {place.get('id')}", place, "name")]
    place_ids, part_ids = {place.get("id") for place in places}, {part.get("id") for part in system["parts"]}
    inside = {place.get("id"): place.get("inside") for place in places}
    for name, outer in inside.items():
        seen = {name}
        while outer and outer not in seen and outer in inside:
            seen.add(outer)
            outer = inside[outer]
        if outer:
            problems.append(f"Place {name}: inside has to name another place, without a circle.")
    nodes = {entry.get("id") for entry in [*system["people"], *system.get("external", [])]}
    problems += [f"Place {name}: a person or an external system has the same id."
                 for name in sorted(map(str, nodes & place_ids))]
    for entry in placed:
        if entry.get("part") not in part_ids or entry.get("place") not in place_ids:
            problems.append(f"Placed {entry.get('part')} in {entry.get('place')}: no such part or place.")
        node = entry.get("id") or f"{entry.get('part')}_{entry.get('place')}"
        if node in nodes | place_ids:
            problems.append(f"Placed {node}: the id is used twice.")
        nodes.add(node)
    problems += [f"Part {name} is placed nowhere." for name in
                 sorted(map(str, part_ids - {entry.get("part") for entry in placed}))]
    for link in deployment["links"]:
        where = f"Deployment link {link.get('from')} to {link.get('to')}"
        problems += list_missing(where, link, "what")
        problems += [f"{where}: there is no {end}." for end in (link.get("from"), link.get("to")) if end not in nodes]
    return problems


def check_extra_diagrams(design: dict[str, Any]) -> list[str]:
    problems = []
    for extra in design.get("extra_diagrams", []):
        problems += list_missing(f"Extra diagram {extra.get('id')}", extra, "id", "title", "mermaid")
        if extra.get("id") in ("context", "containers", "deployment") or not NAME.fullmatch(str(extra.get("id"))):
            problems.append(f"Extra diagram {extra.get('id')}: needs an id of its own in small Latin letters.")
    return problems


def check_design(design: Any) -> list[str]:
    """Everything that stops a build."""
    problems = check_sheet_shape(design)
    if problems:
        return problems
    problems = check_filled(design) + check_answers(design) + check_choices(design) + check_extra_diagrams(design)
    sheet = evaluate_sheet(design)
    problems += sheet.problems
    if sheet.missing:
        problems.append(f"Values without a number: {', '.join(sheet.missing)}. Fill them or remove them.")
    shape = check_system_shape(design["system"])
    return problems + (shape or check_system(design["system"]) + check_deployment(design["system"]))


def list_notes(design: dict[str, Any], prose: str = "") -> list[str]:
    """What is allowed and often a mistake. `prose` is the text written by hand, where marks use values too."""
    notes = []
    parts = len(design["system"]["parts"])
    if parts > MAX_PARTS:
        notes.append(f"{parts} parts are hard to read on one diagram: above {MAX_PARTS} merge what belongs together.")
    long_labels = [link["what"] for link in design["system"]["links"] if len(link["what"]) > MAX_LABEL]
    if long_labels:
        notes.append(f"Labels above {MAX_LABEL} characters cover the diagram, shorten: {'; '.join(long_labels)}.")
    formulas = {name: parse_formula(entry["formula"]) for name, entry in design["values"].items() if "formula" in entry}
    hidden = {name: numbers for name, node in formulas.items() if (numbers := list_numbers(node) - CONVERSIONS)}
    if hidden:
        spelled = "; ".join(f"{name} ({', '.join(map(str, sorted(numbers)))})" for name, numbers in hidden.items())
        notes.append("Numbers inside formulas show no source. Make each guess, limit or allowance a value, leave "
                     f"conversions and plain counts: {spelled}.")
    typed = [choice["need"] for choice in design["choices"] if TYPED_PRICE.search(INLINE.sub("", choice["why"]))]
    if typed:
        notes.append("Prices typed by hand stay the same when an answer changes. Unless it is the price of one unit, "
                     f"compute it in values and write its mark: {'; '.join(typed)}.")
    used = {*design["key_values"], *design["budget"]}
    used |= {goal[side] for goal in design["goals"] for side in ("actual", "limit") if side in goal}
    used |= {match["name"] for match in INLINE.finditer(json.dumps(design, ensure_ascii=False) + prose)}
    used = used.union(*map(list_names, formulas.values()))
    unused = [name for name in design["values"] if name not in used]
    if unused:
        notes.append(f"Nothing uses these values: {', '.join(unused)}. Remove them unless a reader needs them.")
    return notes


def check_architecture(text: str, blocks: set[str], design: dict[str, Any]) -> list[str]:
    """Whether the hand-written document still shows everything that design.json holds."""
    needed = {"numbers", "budget", "goals", "choices", "parts", "diagram:context", "diagram:containers",
              "diagram:deployment"}
    needed |= {f"diagram:{extra['id']}" for extra in design.get("extra_diagrams", [])}
    problems = [f"architecture.md has no block {name}." for name in sorted(needed - blocks)]
    prose = re.sub(r"<!-- ([a-z:0-9_-]+) -->.*?<!-- /\1 -->", "", text, flags=re.DOTALL)
    if re.search(r"\b(TODO|TBD)\b|<[A-Z][^<>\n]{3,}>", prose):
        problems.append("architecture.md still has placeholders.")
    return problems


def check_links(file: Path) -> list[str]:
    """Links to files that are not there. Addresses and links inside the page are left alone."""
    text = re.sub(r"```.*?```", "", file.read_text(encoding="utf-8"), flags=re.DOTALL)
    targets = [plain or bracketed for bracketed, plain in re.findall(r"\]\((?:<([^>]+)>|([^)\s]+))\)", text)]
    files = {target.split("#")[0] for target in targets if not re.match(r"[a-z]+:|#", target)}
    return [f"{file.name} links to {target}, which is not there." for target in sorted(files)
            if not (file.parent / unquote(target)).exists()]


def check_decision(name: str, text: str) -> list[str]:
    return [f"{name}: there is no heading {heading}." for heading in DECISION_HEADINGS if heading not in text]
