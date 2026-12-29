"""Build an assessed repository, run its tests and check its dependencies in a copy, only when the person agreed.

    run_tests.py <repository> --out <folder> [--build "npm run build"] [--command "npm run test:coverage"]
                 [--audit "npm audit --json"] [--folder backend] [--services <file>] [--name <name of the repository>] [--network]
                 [--instead-of "npm rum test"] [--timeout SECONDS]

This runs code of somebody else's project, so it is not among the scripts that the skill may start on its own.
The copy is a fresh checkout of the last commit, with changed and staged files as they lie on the disk and with the
installed packages. Everything else stays behind: settings files, which may hold real passwords, are named in
`settings_left_out`, other new files in `new_files_left_out`. The commands run in the copy with an empty home and without the credentials of the environment. Where the system allows it, the
network is blocked, unless `--network` or `--services` is given. That is no sandbox: the code can still read the
files of the user who runs it. Dependencies are never installed.

`--audit` always has the network: it asks a service about the packages of the project, so their names and versions
may leave the machine. Its exit code says nothing about success, because such tools also fail when they find
something: read the output.

`--services` names a file such as this one. The containers get free ports, so nothing that already runs is touched:

    {"services": [{"name": "db", "image": "postgres:16", "port": 5432, "settings": {"POSTGRES_PASSWORD": "x"},
                   "ready": "pg_isready -h 127.0.0.1"}],
     "settings": {"DATABASE_URL": "postgres://postgres:x@127.0.0.1:{port:db}/postgres", "PORT": "{port:web}"}}

Every service needs `ready`, a command inside the container that fails until the service answers. An open port proves
nothing, because Docker opens it at once. Only for an image without a shell write `"ready": false`: then
`ready_not_checked` in the result names the service.

`--instead-of` names an earlier command in the same folder that was a mistake of the one who typed it. Its record
stays, with `replaced_by`, and no longer counts.

The results are in `<out>/tests.json`, and the whole output without secrets in `<out>/run-output/`. Reports of coverage go to `<out>/test-run/`, where `scan_repo.py analyze`
reads them and removes them. The copy and the containers are deleted.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

# `python3 -I` leaves the folder of this script out of sys.path. Only this folder of the plugin goes back in:
# never the assessed repository or the working folder. No bytecode is written into the plugin.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common.environment import (  # noqa: E402
    KEPT_VARIABLES,
    network_block,
    network_settings,
    package_folders,
    proxy_logins,
)
from common.results import COVERAGE_REPORTS, RESULTS_FOLDER, RUN_OUTPUT_FOLDER, TEST_RUN_FOLDER  # noqa: E402
from common.services import NotStarted, filled, read_services, running  # noqa: E402
from scan.git import (  # noqa: E402
    committed_files,
    folder_in_last_commit,
    git_facts,
    in_last_commit,
    staged_files,
    unknown_files,
)

LOOKS_SECRET = re.compile(
    r"(?<=://)[^:/\s]+:[^@/\s]+(?=@)|(?<==)\S+|(?i:(?<=password: )|(?<=secret: )|(?<=token: ))\S+"
    r"|\b(?=[\w+=-]*\d)(?=[\w+=-]*[a-z])(?=[\w+=-]*[A-Z])[\w+=-]{12,}|\b(?=[\w+=-]*\d)(?=[\w+=-]*[A-Za-z])[\w+=-]{20,}"
)
# These two are exact enough for the output of `--audit`, where numbers of advisories and versions have to survive.
LOGIN_IN_ADDRESS = re.compile(r"(?<=://)[^/\s\"'<>]+(?=@)")
NAMED_SECRET = re.compile(
    r"((?<![a-z0-9])(?:_auth|_?auth[-_]?token|_?password|passwd|secret|token|api[-_]?key|authorization)"
    r"\\?[\"']?[ \t]*[=:][ \t]*(\\?[\"'])?(?:bearer |basic )?)(?(2)[^\"'\n]+|(?![{\[])[^\s\"']+)",
    re.IGNORECASE,
)
SETTINGS = re.compile(r"(^\.env|\.env$|\.env\.|secret|credential)", re.IGNORECASE)
LOCAL_SETTINGS = re.compile(r"(^\.env|\.env$|\.env\.|^credentials)", re.IGNORECASE)
EXAMPLE = re.compile(r"example|sample|template|dist$", re.IGNORECASE)
# A program that reads credentials is code. A shell script is not in the list: it often sets them.
SOURCE_CODE = re.compile(
    r"^credentials.*\.(py|jsx?|mjs|cjs|tsx?|vue|java|kt|scala|cs|go|rs|rb|php|swift|dart)$", re.IGNORECASE
)
DEPENDENCIES = {"node_modules", ".venv", "venv", "vendor", ".yarn"}
# A virtual environment of Python with any name, and a restored project of .NET.
PACKAGE_MARKS = ("pyvenv.cfg", "project.assets.json")
PACKAGE_FILES = {".pnp.cjs", ".pnp.loader.mjs"}
TIMEOUT_S = 1800.0
Json = dict[str, Any]
TAIL = 25


def holds_packages(folder: Path) -> bool:
    """Recognise installed packages by the name of the folder or by what lies in it."""
    return folder.name in DEPENDENCIES or any((folder / mark).is_file() for mark in PACKAGE_MARKS)


def copy_repository(repo: Path, copy: Path, out: Path) -> Json:
    """Copy a fresh checkout with the installed packages, and name the settings and new files that stayed behind."""
    facts = git_facts(repo)
    file_belongs, folder_belongs = in_last_commit(repo, facts), folder_in_last_commit(repo, facts)
    committed, staged = committed_files(repo, facts), staged_files(repo, facts)
    staged_folders = {parent.as_posix() for name in staged for parent in Path(name).parents}
    private: list[str] = []
    packages: set[Path] = set()

    def is_private(name: str, relative: str) -> bool:
        if not LOCAL_SETTINGS.search(name) or SOURCE_CODE.search(name) or relative in committed:
            return False
        # Without git and in a submodule nobody says whether the file is committed: only an example is safe.
        unknown = "commit" not in facts or file_belongs(relative)
        return not (unknown and EXAMPLE.search(name))

    def leave(folder: str, names: list[str]) -> set[str]:
        here = Path(folder)
        inside = here.relative_to(repo)
        left = {name for name in names if name == ".git" or name.startswith(RESULTS_FOLDER) or here / name == out}
        if packages & {here, *here.parents}:
            return left
        for name in set(names) - left:
            relative = (inside / name).as_posix()
            if holds_packages(here / name):
                packages.add(here / name)
                belongs = True
            elif (here / name).is_dir() and not (here / name).is_symlink():
                belongs = folder_belongs(relative) or relative in staged_folders
            elif is_private(name, relative):
                private.append(relative)
                belongs = False
            else:
                belongs = file_belongs(relative) or relative in staged or name in PACKAGE_FILES
            if not belongs:
                left.add(name)
        return left

    shutil.copytree(repo, copy, symlinks=True, ignore=leave)
    for current, folders, names in os.walk(copy, followlinks=False):
        for name in (*folders, *names):
            link = Path(current) / name
            if link.is_symlink() and os.path.isabs(os.readlink(link)):
                target = Path(os.readlink(link))
                if target == repo or repo in target.parents:
                    link.unlink()
                    link.symlink_to(copy / target.relative_to(repo))
    ours = lambda name: name.startswith(RESULTS_FOLDER) or repo / name == out
    copied = lambda name: name in PACKAGE_FILES or any(repo / name in (one, *one.parents) for one in packages)
    fresh = [name for name in unknown_files(repo, facts) if not ours(name) and not copied(name) and name not in private]
    return {"settings_left_out": sorted(private), "new_files_left_out": fresh}


def known_values(copy: Path) -> list[str]:
    """Return the values of settings files, longest first, so that no output of the tests can show them."""
    values = set()
    for current, folders, names in os.walk(copy, followlinks=False):
        folders[:] = [name for name in folders if not holds_packages(Path(current) / name)]
        for name in filter(SETTINGS.search, names):
            path = Path(current) / name
            if path.is_file() and path.stat().st_size < 100_000:
                text = path.read_text(encoding="utf-8", errors="replace")
                values |= {
                    value for value in re.findall(r"[=:]\s*[\"']?([^\s\"']{8,})", text) if re.search(r"\d", value)
                }
    return sorted(values, key=len, reverse=True)


def without_values(text: str, values: list[str]) -> str:
    for value in values:
        text = text.replace(value, "[masked]")
    return NAMED_SECRET.sub(r"\1[masked]", LOGIN_IN_ADDRESS.sub("[masked]", text))


def masked(line: str, values: list[str]) -> str:
    return LOOKS_SECRET.sub("[masked]", without_values(line, values))[:300]


def execute(
    command: list[str], folder: Path, home: Path, settings: dict[str, str], timeout: float
) -> tuple[int | None, str]:
    kept = {name: os.environ[name] for name in KEPT_VARIABLES if name in os.environ}
    environment = {
        **kept,
        **package_folders(),
        "HOME": str(home),
        "CI": "1",
        "NO_COLOR": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        **settings,
    }
    process = subprocess.Popen(
        command,
        cwd=folder,
        env=environment,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        start_new_session=True,
    )
    try:
        output, _ = process.communicate(timeout=timeout)
        return process.returncode, output
    except subprocess.TimeoutExpired:
        stop(process)
        output, _ = process.communicate()
        return None, output
    finally:
        # Also what the command left in the background, such as a server that the tests started.
        stop(process)


def stop(process: subprocess.Popen[str]) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(process.pid, signal.SIGKILL)


def keep_reports(copy: Path, target: Path, started: float) -> list[str]:
    kept = []
    for current, folders, names in os.walk(copy, followlinks=False):
        folders[:] = [name for name in folders if not holds_packages(Path(current) / name)]
        for name in names:
            report = Path(current) / name
            if COVERAGE_REPORTS.match(name) and not report.is_symlink() and report.stat().st_mtime >= started:
                relative = report.relative_to(copy)
                (target / relative).parent.mkdir(parents=True, exist_ok=True)
                text = report.read_text(encoding="utf-8", errors="replace").replace(f"{copy}/", "")
                (target / relative).write_text(text, encoding="utf-8")
                kept.append(relative.as_posix())
    return sorted(kept)


def attempt(what: str, command: str, place: Path, home: Path, options: argparse.Namespace, more: Json) -> Json:
    """Run one command of the project, keep its output in a file and describe how it ended."""
    started = time.time()
    prefix = [] if what == "audit" else more["prefix"]
    # Only the check of dependencies needs the way to the network, and the address of a proxy may hold a password.
    settings = {**network_settings(), **more["settings"]} if what == "audit" else more["settings"]
    code, output = execute([*prefix, "sh", "-c", command], place, home, settings, options.timeout)
    if what == "audit":
        # Numbers of advisories look like secrets, and the output is the answer of a public service.
        shown = without_values(output, [*more["values"], *proxy_logins()])
        result = "timed out" if code is None else "ran, read the output"
    else:
        shown = "\n".join(masked(line, more["values"]) for line in output.splitlines())
        result = "passed" if code == 0 else "timed out" if code is None else "failed"
    name = "-".join(re.findall(r"[\w.]+", f"{more['repository']} {more['folder']} {what}".replace(" . ", " ")))
    file = more["output"] / f"{name}-{hashlib.sha256(command.encode()).hexdigest()[:6]}.txt"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(shown.rstrip("\n") + "\n", encoding="utf-8")
    record = {
        "what": what,
        "command": command,
        "network": "blocked by the system" if prefix else "not blocked",
        "result": result,
        "exit_code": code,
        "seconds": round(time.time() - started),
        "output": str(file),
    }
    if code != 0 and what != "audit":
        record["last_lines"] = shown.splitlines()[-TAIL:]
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--build", help="the command that builds the project, as the project documents it")
    parser.add_argument("--command", help="the command that runs the tests, as the project documents it")
    parser.add_argument("--audit", help="the command that checks dependencies, such as `npm audit --json`")
    parser.add_argument("--folder", default=".", help="where to run them, inside the repository")
    parser.add_argument("--services", type=Path, help="a file with containers to start and settings to pass")
    parser.add_argument("--name", help="name of the repository in inventory.json, if there are several")
    parser.add_argument("--network", action="store_true", help="for tests that need a service of this machine")
    parser.add_argument("--instead-of", help="an earlier command in this folder that was a mistake of yours")
    parser.add_argument("--timeout", type=float, default=TIMEOUT_S, help="for each of the commands")
    options = parser.parse_args()
    repo, out = options.repository.expanduser().resolve(), options.out.expanduser().resolve()
    # An absolute path or `..` would lead out of the copy, into the real project.
    folder = (repo / options.folder).resolve()
    inside = folder == repo or repo in folder.parents
    if not inside or not folder.is_dir() or not (out / "inventory.json").is_file():
        parser.error("name a folder of the repository and the results folder that inventory made")
    wanted = (("build", options.build), ("tests", options.command), ("audit", options.audit))
    commands = [(what, text) for what, text in wanted if text]
    if not commands:
        parser.error("name a command: --build, --command or --audit")
    stored, name = out / "tests.json", options.name or repo.name
    earlier = json.loads(stored.read_text(encoding="utf-8")) if stored.is_file() else []
    place_of = lambda item: (item["repository"], item["folder"], item.get("what", "tests"))
    mistakes = [
        (item, text)
        for item in earlier
        for what, text in commands
        if place_of(item) == (name, folder.relative_to(repo).as_posix(), what) and item["command"] == options.instead_of
    ]
    if options.instead_of and not mistakes:
        parser.error("--instead-of: tests.json has no such command for this folder")
    # Without this a stopped script would leave its containers and the copy behind.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    common: Json = {
        "repository": name,
        "folder": folder.relative_to(repo).as_posix(),
        "date": f"{datetime.date.today():%Y-%m-%d}",
    }
    records: list[Json] = []
    not_removed: list[str] = []
    try:
        services, settings = read_services(options.services)
        common["services"] = [item["image"] for item in services]
        if unchecked := [item["name"] for item in services if item["ready"] is False]:
            common["ready_not_checked"] = unchecked
        prefix = [] if options.network or services else network_block()
        with running(services, not_removed) as ports, tempfile.TemporaryDirectory(prefix="assess-tests-") as temporary:
            copy, home = Path(temporary) / repo.name, Path(temporary) / "home"
            home.mkdir()
            common |= copy_repository(repo, copy, out)
            more = {
                **common,
                "prefix": prefix,
                "settings": filled(settings, ports),
                "values": known_values(copy),
                "output": out / RUN_OUTPUT_FOLDER,
            }
            place, started = copy / folder.relative_to(repo), time.time()
            if not place.is_dir():
                raise NotStarted(f"{common['folder']} is not in the copy, because it is not in the last commit")
            for what, text in commands:
                records.append({**common, **attempt(what, text, place, home, options, more)})
            records[-1]["coverage_reports"] = keep_reports(copy, out / TEST_RUN_FOLDER / name, started - 1)
    except NotStarted as error:
        records = [
            {**common, "what": what, "command": text, "result": "not started", "reason": str(error)}
            for what, text in commands
        ]
    if not_removed:
        records = [{**record, "containers_not_removed": not_removed} for record in records]
    for item, text in mistakes:
        item["replaced_by"] = text
    key = lambda item: (*place_of(item), item["command"])
    replaced = {key(record) for record in records}
    kept = [item for item in earlier if key(item) not in replaced]
    without_output = [{name: value for name, value in item.items() if name != "last_lines"} for item in records]
    stored.write_text(json.dumps([*kept, *without_output], indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(records, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
