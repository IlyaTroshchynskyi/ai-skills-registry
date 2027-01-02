"""Documents that follow from design.json: estimates, assumptions, and the marked blocks of architecture.md."""

from __future__ import annotations

import re
from typing import Any

from model.errors import ExpectedError
from model.sheet import ASSUMPTION, CHOICE, check_goals, rank_assumptions
from model.wording import (
    GENERATED, INLINE, format_number, format_price, format_result, get_words, spell_formula)

MAX_EFFECTS = 3
ANY_MARK = re.compile(r"<!--\s*=.*?-->")
FIRST_LINE = f"<!-- {GENERATED} -->\n"
BLOCK = re.compile(r"<!-- (?P<name>[a-z]+(?::[a-z0-9_-]+)?) -->\n(?P<old>.*?)<!-- /(?P=name) -->", re.DOTALL)


def clean_cell(text: str) -> str:
    """A bar or a line break would end the cell. Narrow spaces inside numbers stay."""
    return re.sub(r"[\r\n]+", " ", text.replace("|", "/"))


def draw_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = [headers, ["---"] * len(headers), *rows]
    return "\n".join(f"| {' | '.join(clean_cell(cell) for cell in line)} |" for line in lines) + "\n"


def describe_source(source: str, words: dict[str, str], why: str = "") -> str:
    if source == ASSUMPTION:
        return words["assumption"]
    if source == CHOICE:
        return f"{words[CHOICE]}: {why}"
    answer = re.fullmatch(r"answer (\d+)", source)
    if answer:
        return f"{words['answer']} {answer.group(1)}"
    return f"[{re.sub(r'^https?://(www[.])?|/.*$', '', source)}]({source})"


def write_estimates(design: dict[str, Any], results: dict[str, float]) -> str:
    words, language = get_words(design), design.get("language", "en")
    parts = [FIRST_LINE, f"# {words['estimates_title']}: {design['title']}\n", f"{words['generated']}\n"]
    for section in design["sections"]:
        rows = []
        for name, entry in design["values"].items():
            if entry["section"] == section["id"]:
                origin = (spell_formula(entry["formula"], results, design) if "formula" in entry
                          else describe_source(entry["source"], words, entry.get("why", "")))
                rows.append([entry["label"], origin, format_result(results[name], entry, language)])
        if rows:
            parts += [f"## {section['title']}\n",
                      draw_table([words["value"], f"{words['formula']} / {words['source'].lower()}", words["result"]],
                                 rows)]
    if design.get("prices"):
        rows = [[price["label"], describe_tiers(price, language), describe_source(price["source"], words),
                 price["date"]] for price in design["prices"].values()]
        parts += [f"## {words['prices_title']}\n",
                  draw_table([words["price"], words["value"], words["source"], words["date"]], rows)]
    return "\n".join(parts)


def describe_tiers(price: dict[str, Any], language: str) -> str:
    lower, spelled = 0, []
    for upper, unit_price in price["tiers"]:
        limit = f"> {format_number(lower, language)}" if upper is None else f"≤ {format_number(upper, language)}"
        is_only = len(price["tiers"]) == 1
        spelled.append(format_price(unit_price, price["currency"], language) + ("" if is_only else f" ({limit})"))
        lower = upper
    return f"{'; '.join(spelled)} / {price['unit']}"


def write_assumptions(design: dict[str, Any], results: dict[str, float]) -> str:
    words, language = get_words(design), design.get("language", "en")
    rows = []
    for row in rank_assumptions(design, results):
        entry = design["values"][row["name"]]
        effects = [f"{design['values'][key]['label']}: {effect:+.0%}"
                   for key, effect in list(row["effects"].items())[:MAX_EFFECTS]]
        tried = "" if row["is_higher"] else f"{format_result(row['tried'], entry, language)}: "
        breaks = f"{row['breaks'][1]}: × {format_number(row['breaks'][0], language)}" if row["breaks"] else "—"
        rows.append([entry["label"], format_result(results[row["name"]], entry, language), breaks,
                     tried + ("; ".join(effects) or words["no_effect"]), entry["check"]])
    parts = [FIRST_LINE, f"# {words['assumptions_title']}: {design['title']}\n",
             f"{words['assumptions_intro']} {words['generated']}\n",
             draw_table([words["assumption"].capitalize(), words["value"], words["breaks"], words["effect"],
                         words["check"]], rows)]
    guessed = [[answer["topic"], answer["answer"], answer["check"]]
               for answer in design["answers"] if answer["source"] == ASSUMPTION]
    if guessed:
        parts += [f"## {words['answers_title']}\n",
                  draw_table([words["question"], words["assumption"].capitalize(), words["check"]], guessed)]
    return "\n".join(parts)


def draw_blocks(design: dict[str, Any], results: dict[str, float], diagrams: dict[str, str]) -> dict[str, str]:
    """Contents of the blocks that architecture.md marks with comments, by the name of the block."""
    words, language, values = get_words(design), design.get("language", "en"), design["values"]

    def list_rows(names: list[str]) -> list[list[str]]:
        return [[values[name]["label"], format_result(results[name], values[name], language)] for name in names]

    def show(name: str) -> str:
        return format_result(results[name], values[name], language)

    goals = [[goal["label"], show(goal["limit"]),
              *([show(goal["actual"]), words["yes" if goal["is_met"] else "no"]] if "actual" in goal
                else [goal["proof"], words["later"]])] for goal in check_goals(design, results)]
    choices = [[choice["need"], choice["option"], words[choice["decision"]], choice["why"]]
               for choice in design["choices"]]
    parts = [[part["name"], part["technology"], part["does"],
              words["ready_made"] if part["ready_made"] else part["why"]] for part in design["system"]["parts"]]
    blocks = {
        "numbers": draw_table([words["value"], words["result"]], list_rows(design["key_values"])),
        "budget": draw_table([words["value"], words["result"]], list_rows(design["budget"])),
        "goals": draw_table([words["goal"], words["limit"], words["actual"], words["met"]], goals),
        "parts": draw_table([words["part"], words["technology"], words["does"], words["origin"]], parts),
        "choices": draw_table([words["need"], words["option"], words["decision"], words["why"]], choices),
    }
    return blocks | {f"diagram:{name}": f"```mermaid\n{text}```\n" for name, text in diagrams.items()}


def fill_values(text: str, design: dict[str, Any], results: dict[str, float]) -> str:
    """Numbers inside sentences: <!-- =monthly_cost -->$76<!-- / --> shows only $76 and follows the sheet."""
    unknown = sorted({match["name"] for match in INLINE.finditer(text)} - results.keys())
    if unknown:
        raise ExpectedError(f"The text marks values that design.json does not have: {', '.join(unknown)}.")

    def fill(match: re.Match[str]) -> str:
        name = match["name"]
        shown = format_result(results[name], design["values"][name], design.get("language", "en"))
        return f"<!-- ={name} -->{shown}<!-- / -->"

    return INLINE.sub(fill, text)


def fill_blocks(text: str, blocks: dict[str, str]) -> str:
    unknown = sorted({match["name"] for match in BLOCK.finditer(text)} - blocks.keys())
    if unknown:
        raise ExpectedError(f"architecture.md marks unknown blocks: {', '.join(unknown)}. "
                            f"Known: {', '.join(blocks)}.")
    return BLOCK.sub(lambda match: f"<!-- {match['name']} -->\n{blocks[match['name']]}<!-- /{match['name']} -->", text)


def list_broken_marks(text: str) -> list[str]:
    """Marks that build does not fill: without the closing half, or with a name it does not read."""
    return ANY_MARK.findall(INLINE.sub("", text))


def list_blocks(text: str) -> set[str]:
    return {match["name"] for match in BLOCK.finditer(text)}
