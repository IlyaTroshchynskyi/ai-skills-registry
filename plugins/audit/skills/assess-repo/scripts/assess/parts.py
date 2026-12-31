"""The parts of the plan, their files and signs, and the results their agents wrote."""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from common.results import read_json

from assess.constants import ALWAYS, BUGS_ID, BUGS_PREFIX, DATED, INFRA_ID, RUBRICS, SETUP, SIGN_ROW, Json


class Files:
    """The files of the inventory and the folders where they really are."""

    def __init__(self, inventory: Json) -> None:
        self.entries: dict[str, Json] = {entry["file"]: entry for entry in inventory["files"]}
        self.roots = [(item["prefix"], Path(item["path"])) for item in inventory["repositories"]]
        self.names = {item["name"]: item["path"] for item in inventory["repositories"]}

    def path(self, name: str) -> Path | None:
        for prefix, root in self.roots:
            if name.startswith(prefix):
                path = root / name.removeprefix(prefix)
                return path if root in path.resolve().parents and path.is_file() else None
        return None

    def name(self, path: Path) -> str | None:
        for prefix, root in self.roots:
            if root in path.parents:
                return prefix + path.relative_to(root).as_posix()
        return None

    def inside(self, folder: str) -> list[str]:
        """Return the hand-written files of a folder, tests left out."""
        return [
            name
            for name, entry in self.entries.items()
            if under(name, [folder]) and entry["kind"] != "test" and by_hand(entry)
        ]


def by_hand(entry: Json) -> bool:
    return not entry.get("generated") and entry["kind"] not in {"binary or too large", "lock file"}


def files_of(out: Path) -> Files:
    return Files(read_json(out / "inventory.json"))


def rubric_signs(kind: str) -> dict[str, list[str]]:
    signs: dict[str, list[str]] = {}
    for code, level, number in SIGN_ROW.findall(RUBRICS[kind].read_text(encoding="utf-8")):
        signs.setdefault(code, []).append(f"{code}-{level}{number}")
    return signs


def under(file: str, paths: Iterable[str]) -> bool:
    return any(path in {".", "./", ""} or file == path or file.startswith(path.rstrip("/") + "/") for path in paths)


def parts_of(plan: Json) -> list[Json]:
    """Return the parts of the plan. Without the infrastructure the first one also takes the setup of the project."""
    if plan.get("infrastructure"):
        return [*plan["components"], plan["infrastructure"]]
    first, *others = plan["components"]
    chosen = set(first.get("criteria") or ALWAYS)
    return [{**first, "setup": bool(chosen & set(ALWAYS))}, *others]


def setup_owner(plan: Json) -> str:
    return INFRA_ID if plan.get("infrastructure") else plan["components"][0]["id"]


def with_bugs(out: Path, plan: Json) -> list[Json]:
    """Add the search for bugs to the parts, if the plan asks for it and its task was made."""
    bugs = {"id": BUGS_ID, "prefix": BUGS_PREFIX, "about": "wrong behaviour in critical scenarios", "paths": []}
    asked = plan.get("bugs") and (out / "tasks" / f"{BUGS_ID}.json").is_file()
    return [*parts_of(plan), *([bugs] if asked else [])]


def criteria_of(part: Json) -> list[str]:
    """The setup of a project is assessed once: with the infrastructure, or else by the first part.

    The criteria for language models go only to the parts of which the plan says that they use one.
    """
    if part["id"] == INFRA_ID:
        return part.get("criteria") or [*rubric_signs("infra"), *SETUP]
    own = [code for code in rubric_signs("code") if code not in SETUP]
    model = rubric_signs("llm") if part.get("language_model") else ()
    return part.get("criteria") or [*own, *model, *(ALWAYS if part.get("setup") else ())]


def needs_support_dates(part: Json) -> bool:
    return bool(DATED & set(criteria_of(part)))


def expected_signs(part: Json) -> list[str]:
    if part["id"] == BUGS_ID:
        return []
    signs = {code: found for kind in RUBRICS for code, found in rubric_signs(kind).items()}
    wanted = criteria_of(part)
    unknown = set(wanted) - signs.keys()
    if unknown:
        raise SystemExit(f"{part['id']}: unknown criteria {sorted(unknown)}")
    return [sign for code in wanted for sign in signs[code]]


def rules_for(part: Json) -> list[str]:
    order = ("infra", "code") if part["id"] == INFRA_ID else ("code", "llm", "infra")
    kinds = [kind for kind in order if rubric_signs(kind).keys() & set(criteria_of(part))]
    return ["assessor-guide.md", "verdict-rules.md", *(RUBRICS[kind].name for kind in kinds)]


def owners(files: Files, plan: Json) -> dict[str, str]:
    """Give every file to one part: the one that names the longest path to it."""
    result: dict[str, tuple[int, str]] = {}
    for part in plan["components"]:
        for path in part["paths"]:
            length = len(path.strip("./"))
            for name in files.entries:
                if under(name, [path]) and length > result.get(name, (-1, ""))[0]:
                    result[name] = (length, part["id"])
    return {name: owner for name, (_, owner) in result.items()}


def folder_of(name: str) -> str:
    return "/".join(name.split("/")[:-1][:4]) + "/"


def line_range(text: Any) -> tuple[int, int] | None:
    match = re.fullmatch(r"\s*(\d+)\s*(?:[-–]\s*(\d+))?\s*", str(text))
    if not match:
        return None
    first = int(match.group(1))
    return first, int(match.group(2) or first)


def place_of(files: Files, text: str) -> tuple[str, tuple[int, int] | None]:
    """Split `src/a.ts:10-20` into the file and its lines. Without lines the whole file or folder is meant."""
    name, _, lines = text.rpartition(":")
    span = line_range(lines) if name and not files.path(text) else None
    return (name, span) if span else (text, None)
