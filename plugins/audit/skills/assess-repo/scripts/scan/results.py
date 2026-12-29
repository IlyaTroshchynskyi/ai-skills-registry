"""Name the results folder, copy the rules into it for the agents, and compare the files before and after."""

from __future__ import annotations

import datetime
import shutil
from pathlib import Path
from typing import Any

from common.results import RESULTS_FOLDER

SKILL = Path(__file__).resolve().parents[2]
RULES = (
    "references/assessor-guide.md",
    "references/verdict-rules.md",
    "references/bug-guide.md",
    "references/rubric-code.md",
    "references/rubric-infra.md",
    "references/rubric-llm.md",
    "references/tools.md",
    "report-template.md",
)


def changed_files(before: list[dict[str, Any]], after: list[dict[str, Any]]) -> dict[str, list[str]]:
    old = {entry["file"]: entry.get("sha256") for entry in before}
    new = {entry["file"]: entry.get("sha256") for entry in after}
    return {
        "changed": sorted(name for name in old.keys() & new.keys() if old[name] != new[name]),
        "added": sorted(new.keys() - old.keys()),
        "removed": sorted(old.keys() - new.keys()),
    }


def new_results_folder(repo: Path) -> Path:
    name = f"{RESULTS_FOLDER}{datetime.date.today():%Y-%m-%d}"
    number = 1
    while (repo / (name if number == 1 else f"{name}-{number}")).exists():
        number += 1
    return repo / (name if number == 1 else f"{name}-{number}")


def copy_rules(out: Path) -> None:
    (out / "rules").mkdir(exist_ok=True)
    for name in RULES:
        shutil.copyfile(SKILL / name, out / "rules" / Path(name).name)


def remove_rules(out: Path) -> None:
    for name in RULES:
        (out / "rules" / Path(name).name).unlink(missing_ok=True)
    if (out / "rules").is_dir() and not any((out / "rules").iterdir()):
        (out / "rules").rmdir()
