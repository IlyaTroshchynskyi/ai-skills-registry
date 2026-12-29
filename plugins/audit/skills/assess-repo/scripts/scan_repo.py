"""List the files of one or more repositories, run the installed analyzers, and prove nothing was changed.

    scan_repo.py inventory <repository> [<repository> ...] [--out <folder>]
    scan_repo.py analyze   --out <folder> [--timeout SECONDS] [--offline] [--update-database]
    scan_repo.py verify    --out <folder>

Only the files of the last commit are assessed, as they lie on the disk, and no earlier commit is looked at. With
several repositories every file name starts with the name of its repository. `inventory` also copies the
rules and rubrics into the folder for the results, because the agents may not read the files of a plugin;
`verify` is the last step and removes that copy. The repositories are only read: nothing is built, installed or
imported from them. Analyzers get their own configuration, an empty home and working folder, an environment
without credentials and, where the system allows it, no network. A tool that is not installed is recorded and
skipped. Only the type, file and line of a secret are kept. Raw output of tools is never written to disk. `analyze` makes one request to the network: it
downloads the whole public table of support dates, which says nothing about the project. `--offline` leaves it out.
`--update-database` first downloads the public database of vulnerabilities for trivy, which says nothing either.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# `python3 -I` leaves the folder of this script out of sys.path. Only this folder of the plugin goes back in:
# never the assessed repository or the working folder. No bytecode is written into the plugin.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common.results import write_json  # noqa: E402
from scan.coverage import all_coverage  # noqa: E402
from scan.database import update_database  # noqa: E402
from scan.inventory import build_inventory, named_repositories, summary  # noqa: E402
from scan.results import changed_files, copy_rules, new_results_folder, remove_rules  # noqa: E402
from scan.running import TOOL_TIMEOUT_S, analyze  # noqa: E402
from scan.support import save_support_dates  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("inventory", "analyze", "verify"))
    parser.add_argument("repositories", type=Path, nargs="*", help="for inventory only")
    parser.add_argument("--out", type=Path, help="by default repo-assessment-<date> in the first repository")
    parser.add_argument("--timeout", type=float, default=TOOL_TIMEOUT_S, help="seconds for one analyzer")
    parser.add_argument("--offline", action="store_true", help="do not download the table of support dates")
    parser.add_argument("--update-database", action="store_true", help="download the database of vulnerabilities")
    options = parser.parse_args()
    if options.action == "inventory":
        return start(parser, [path.expanduser().resolve() for path in options.repositories], options.out)
    out = options.out.expanduser().resolve() if options.out else None
    if not out or not (out / "inventory.json").is_file():
        parser.error("--out: name the folder that inventory made")
    inventory = json.loads((out / "inventory.json").read_text(encoding="utf-8"))
    if options.action == "analyze":
        database = {"vulnerability_database": update_database()} if options.update_database else {}
        found = {
            **database,
            **analyze(inventory, options.timeout),
            "coverage": all_coverage(inventory, out),
            "support_dates": save_support_dates(out, options.offline),
        }
        write_json(out / "scan.json", found)
        write_json(out / "inventory.json", inventory)
        print(
            json.dumps(
                {key: value for key, value in found.items() if key != "hits"},
                indent=1,
                ensure_ascii=False,
            )
        )
        return 0
    now = build_inventory(inventory["repositories"], out)
    seen = lambda one: [*one["files"], *one["not_in_last_commit"]]
    difference = changed_files(seen(inventory), seen(now))
    remove_rules(out)
    print(json.dumps(difference, indent=1, ensure_ascii=False))
    return 1 if any(difference.values()) else 0


def start(parser: argparse.ArgumentParser, repos: list[Path], named: Path | None) -> int:
    if not repos:
        parser.error("name at least one repository")
    for repo in repos:
        if not repo.is_dir():
            parser.error(f"{repo} is not a folder")
    out = named.expanduser().resolve() if named else new_results_folder(repos[0])
    # An older assessment would lend its decisions to this one, and a folder above the repository holds the project.
    if out in repos or (out.exists() and (not out.is_dir() or any(out.iterdir()))):
        parser.error(f"the results need a new or empty folder of their own, and {out} is not empty")
    repositories = named_repositories(repos)
    out.mkdir(parents=True, exist_ok=True)
    inventory = build_inventory(repositories, out)
    write_json(out / "inventory.json", inventory)
    copy_rules(out)
    print(json.dumps({"results": str(out), **summary(inventory)}, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
