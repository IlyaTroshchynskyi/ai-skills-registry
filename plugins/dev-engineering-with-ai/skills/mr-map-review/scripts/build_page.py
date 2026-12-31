"""Check source/map.json and build index.html from it.

    build_page.py ~/walkthroughs/mr-269
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

# See collect_change.py: only this folder of the plugin goes back into sys.path, and no bytecode is written.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common.git import ExpectedError, run_git  # noqa: E402
from page.checks import check_map, check_overlaps, list_notes  # noqa: E402
from page.content import build_page_data  # noqa: E402

TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "assets" / "index.tmpl"
DATA_MARKER = "__PAGE_DATA__"


def read_json(path: Path, hint: str) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ExpectedError(f"There is no {path}. {hint}") from None
    except ValueError as error:
        raise ExpectedError(f"{path} is not JSON: {error}") from None


def raise_problems(problems: list[str]) -> None:
    if problems:
        raise ExpectedError("\n".join(problems))


def check_commits(changes: dict[str, Any]) -> None:
    """Nothing points at fetched commits, so git removes them some day, and a project can move to another folder."""
    for sha in changes["range"].values():
        try:
            run_git(changes["repository"], "cat-file", "-e", sha)
        except subprocess.CalledProcessError:
            raise ExpectedError(f"Commit {sha} is no longer in {changes['repository']}. Run collect_change.py again "
                                "and copy map.json into the source folder of the new result.") from None


def build_page(folder: Path) -> tuple[Path, dict[str, Any], list[str]]:
    changes = read_json(folder / "source" / "changes.json", "Run collect_change.py first.")
    code_map = read_json(folder / "source" / "map.json", "The agent writes it, map-format.md beside it has the format.")
    raise_problems(check_map(code_map, changes))
    check_commits(changes)
    page_data = build_page_data(code_map, changes)
    raise_problems(check_overlaps(page_data["nodes"]))
    page_json = json.dumps(page_data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    page = TEMPLATE_PATH.read_text(encoding="utf-8").replace(DATA_MARKER, page_json, 1)
    page_path = folder / "index.html"
    page_path.write_bytes(page.encode("utf-8", "replace"))
    return page_path, page_data, list_notes(code_map, changes)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, help="the folder that collect_change.py printed")
    folder = parser.parse_args().folder.expanduser().resolve()
    try:
        page_path, page_data, notes = build_page(folder)
    except ExpectedError as error:
        print(f"The page was not built:\n{error}", file=sys.stderr)
        return 1
    for note in notes:
        print(f"Note. {note}")
    print(f"Files: {page_data['summary']['fileCount']}, blocks: {len(page_data['nodes'])}, "
          f"edges: {len(page_data['edges'])}, steps: {len(page_data['walkthrough'])}")
    print(f"Page: {page_path.as_uri()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
