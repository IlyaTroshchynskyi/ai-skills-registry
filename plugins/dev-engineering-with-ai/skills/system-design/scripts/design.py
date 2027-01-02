"""Work with design.json: the answers, the calculation sheet and the system, from which the documents are built.

    design.py new docs                                  start docs/architecture/design.json
    design.py show docs/architecture/design.json        compute the sheet, what is missing, goals, weak spots
    design.py show docs/architecture/design.json peak=5 the same with another number, to answer "what if"
    design.py build docs/architecture/design.json       write estimates, assumptions, diagrams, marked blocks
    design.py check docs/architecture/design.json       everything that is still wrong
    design.py drawio docs/architecture/design.json      turn the diagrams into .drawio files
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

# `python3 -I` leaves the folder of the script out of sys.path: only this folder of the plugin goes back.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from model.checks import (  # noqa: E402
    check_architecture, check_decision, check_design, check_links, check_sheet_shape, list_notes)
from model.diagrams import draw_all  # noqa: E402
from model.documents import (  # noqa: E402
    draw_blocks, fill_blocks, fill_values, list_blocks, list_broken_marks, write_assumptions, write_estimates)
from model.drawio import convert_changed, list_changed  # noqa: E402
from model.errors import ExpectedError  # noqa: E402
from model.sheet import Sheet, check_goals, evaluate_sheet, rank_assumptions  # noqa: E402
from model.wording import GENERATED, format_result, spell_formula  # noqa: E402

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "design.json"
ALWAYS_BUILT = ("estimates.md", "assumptions.md", "diagrams/context.mmd", "diagrams/containers.mmd",
                "diagrams/deployment.mmd")


def read_design(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ExpectedError(f"There is no {path}. Start with: design.py new <docs folder>") from None
    except ValueError as error:
        raise ExpectedError(f"{path} is not JSON: {error}") from None


def raise_problems(problems: list[str]) -> None:
    if problems:
        raise ExpectedError("\n".join(f"- {problem}" for problem in problems))


def get_architecture_path(path: Path) -> Path:
    """docs/architecture/design.json belongs to docs/architecture.md."""
    return path.parent.with_suffix(".md")


def refuse_foreign(files: Iterable[Path]) -> None:
    """Files that build writes say so. One that does not is the work of a person."""
    foreign = [str(file) for file in files
               if file.exists() and GENERATED not in file.read_text(encoding="utf-8", errors="replace")]
    if foreign:
        raise ExpectedError(f"Not written by this skill, and build would overwrite them: {', '.join(foreign)}. Ask the "
                            "user to rename them, or take another folder for the documents.")


def start(docs: Path) -> None:
    path = docs / "architecture" / "design.json"
    if path.exists():
        raise ExpectedError(f"{path} is already there: continue with it, or move it away to start again.")
    refuse_foreign(path.parent / name for name in ALWAYS_BUILT)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"Started {path}")
    if get_architecture_path(path).exists():
        print(f"Note. {get_architecture_path(path)} exists. Ask the user before you change it.")


def print_sheet(design: dict[str, Any], sheet: Sheet) -> None:
    language = design.get("language", "en")
    for section in design["sections"]:
        names = [name for name, entry in design["values"].items() if entry["section"] == section["id"]]
        if not names:
            continue
        print(f"\n## {section['title']}")
        for name in names:
            entry = design["values"][name]
            if name not in sheet.results:
                print(f"{name}: waiting")
                continue
            origin = spell_formula(entry["formula"], sheet.results, design) if "formula" in entry else entry["source"]
            print(f"{name}: {format_result(sheet.results[name], entry, language)}  <- {origin}")


def read_changes(pairs: list[str], design: dict[str, Any]) -> dict[str, float]:
    changes = {}
    for pair in pairs:
        name, _, number = pair.partition("=")
        if "value" not in design["values"].get(name, {}):
            raise ExpectedError(f"{name} is no number of the sheet that can be changed: formulas follow the numbers.")
        try:
            changes[name] = float(number)
        except ValueError:
            raise ExpectedError(f"{pair}: write it as {name}=5") from None
    return changes


def show(path: Path, pairs: list[str]) -> None:
    design = read_design(path)
    raise_problems(check_sheet_shape(design))
    for name, number in read_changes(pairs, design).items():
        design["values"][name]["value"] = number
        print(f"What if {name} is {number:g}? The file stays as it is.")
    sheet = evaluate_sheet(design)
    print_sheet(design, sheet)
    answered = {answer.get("question") for answer in design["answers"]}
    print(f"\nAnswered: {len(answered)} of 12")
    if sheet.missing:
        print(f"Without a number: {', '.join(sheet.missing)}")
    for goal in check_goals(design, sheet.results):
        state = {True: "met", False: "NOT MET", None: goal.get("proof", "waiting")}[goal["is_met"]]
        print(f"Goal {goal['label']}: {state} ({goal.get('actual', 'the result')} {goal['rule']} {goal['limit']})")
    for row in rank_assumptions(design, sheet.results)[:5]:
        effects = ", ".join(f"{key} {effect:+.0%}" for key, effect in row["effects"].items()) or "no key value moves"
        breaks = f"; breaks {row['breaks'][1]} at × {row['breaks'][0]:.2g}" if row["breaks"] else ""
        language, entry = design.get("language", "en"), design["values"][row["name"]]
        tried = "20% higher" if row["is_higher"] else f"at {format_result(row['tried'], entry, language)}"
        print(f"Assumption {row['name']} {tried}: {effects}{breaks}")
    raise_problems(sheet.problems)


def list_decisions(design: dict[str, Any], path: Path) -> list[Path]:
    """Files that exist. check names the missing ones."""
    files = [path.parent.parent / "decisions" / name for name in design.get("decisions", [])]
    return [file for file in files if file.is_file()]


def list_expected_files(design: dict[str, Any], path: Path) -> dict[Path, str]:
    results, diagrams = evaluate_sheet(design).results, draw_all(design)
    files = {path.parent / "estimates.md": write_estimates(design, results),
             path.parent / "assumptions.md": write_assumptions(design, results)}
    files |= {path.parent / "diagrams" / f"{name}.mmd": f"{text}%% {GENERATED}\n" for name, text in diagrams.items()}
    architecture = get_architecture_path(path)
    if architecture.exists():
        text = architecture.read_text(encoding="utf-8")
        files[architecture] = fill_values(fill_blocks(text, draw_blocks(design, results, diagrams)), design, results)
    for decision in list_decisions(design, path):
        files[decision] = fill_values(decision.read_text(encoding="utf-8"), design, results)
    return files


def build(path: Path) -> None:
    design = read_design(path)
    raise_problems(check_design(design))
    files = list_expected_files(design, path)
    by_hand = [get_architecture_path(path), *list_decisions(design, path)]
    refuse_foreign(file for file in files if file not in by_hand)
    for file, text in files.items():
        if file.exists() and file.read_text(encoding="utf-8") == text:
            continue
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
        print(f"Wrote {file}")
    print("The documents are up to date.")
    for note in list_notes(design, "\n".join(files.get(file, "") for file in by_hand)):
        print(f"Note. {note}")


def check(path: Path) -> None:
    design = read_design(path)
    raise_problems(check_design(design))
    architecture = get_architecture_path(path)
    if not architecture.exists():
        raise ExpectedError(f"- There is no {architecture}.")
    text = architecture.read_text(encoding="utf-8")
    problems = check_architecture(text, list_blocks(text), design)
    problems += [f"{file} is older than design.json: build again." for file, expected
                 in list_expected_files(design, path).items()
                 if not file.exists() or file.read_text(encoding="utf-8") != expected]
    for name in design.get("decisions", []):
        file = path.parent.parent / "decisions" / name
        problems += ([*check_decision(name, file.read_text(encoding="utf-8")), *check_links(file)] if file.is_file()
                     else [f"There is no {file}."])
    problems += check_marks(design, path) + check_links(architecture) + list_old_drawings(path.parent / "diagrams")
    problems += [f"Goal not met: {goal['label']}. Change the design, or agree on another goal with the user."
                 for goal in check_goals(design, evaluate_sheet(design).results) if goal["is_met"] is False]
    raise_problems(problems)
    print("The generated parts agree with design.json. The prose is not checked: if a number changed, read it again.")


def check_marks(design: dict[str, Any], path: Path) -> list[str]:
    """Marks that build leaves empty: the reader would see a hole in place of the number."""
    unnamed = [file for file in sorted((path.parent.parent / "decisions").glob("*.md"))
               if file.name not in design.get("decisions", []) and "<!-- =" in file.read_text(encoding="utf-8")]
    problems = [f"{file.name} has marks for numbers, but design.json does not name it in decisions." for file in unnamed]
    files = [get_architecture_path(path), *list_decisions(design, path), *unnamed]
    return problems + [f"{file.name}: build cannot read the mark {mark}." for file in files
                       for mark in list_broken_marks(file.read_text(encoding="utf-8"))]


def list_old_drawings(folder: Path) -> list[str]:
    """Drawings made from another Mermaid text. No .drawio files at all are fine."""
    return [f"{file.stem}.drawio is older than {file.name}: run design.py drawio again."
            for file in list_changed(folder) if file.with_suffix(".drawio").exists()]


def draw(path: Path) -> None:
    folder = path.parent / "diagrams"
    if not any(folder.glob("*.mmd")):
        raise ExpectedError("There are no diagrams yet: build first.")
    print(convert_changed(folder))


COMMANDS = {"new": start, "build": build, "check": check, "drawio": draw}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("show", *COMMANDS))
    parser.add_argument("path", type=Path, help="the docs folder for new, design.json for the others")
    parser.add_argument("changes", nargs="*", metavar="name=number", help="only for show")
    arguments = parser.parse_args()
    if arguments.changes and arguments.command != "show":
        parser.error("name=number works only with show")
    try:
        if arguments.command == "show":
            show(arguments.path, arguments.changes)
        else:
            COMMANDS[arguments.command](arguments.path)
    except ExpectedError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
