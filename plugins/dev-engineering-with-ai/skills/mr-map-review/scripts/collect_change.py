"""Read a merge request or a commit from GitLab and git into a new folder in ~/walkthroughs.

    collect_change.py 269
    collect_change.py https://gitlab.example.com/group/project/-/merge_requests/269
    collect_change.py e4fe3193

Run it from the project's folder. It only reads: a commit that is missing locally is fetched without a branch.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from itertools import count
from pathlib import Path
from typing import Any

# `python3 -I` leaves the folder of this script out of sys.path. Only this folder of the plugin goes back in,
# never the project or the working folder. No bytecode is written into the plugin.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from change.brief import build_brief, build_full_diff  # noqa: E402
from change.files import (  # noqa: E402
    count_commits, fetch_missing_commit, find_commit_range, find_remote, list_changed_files, list_commits, read_commit,
    shorten_diff,
)
from change.gitlab import (  # noqa: E402
    GitlabError, find_full_sha, find_merge_request_of_commit, list_task_references, read_merge_request, read_project,
    read_task,
)
from change.target import parse_target  # noqa: E402
from common.git import ExpectedError, find_repository_root, has_commit  # noqa: E402

FORMAT_PATH = Path(__file__).resolve().parent.parent / "references" / "map-format.md"


def collect_merge_request(repository: Path, remote: str, iid: int) -> dict[str, Any]:
    merge_request = read_merge_request(repository, iid)
    base, head = merge_request["base"], merge_request["head"]
    if not base or not head:
        raise ExpectedError(f"GitLab has not worked out the changes of !{iid} yet. Try again in a minute.")
    fetch_missing_commit(repository, remote, head, f"refs/merge-requests/{iid}/head")
    fetch_missing_commit(repository, remote, base, base)
    return {
        "name": f"mr-{iid}", "merge_request": merge_request, "merge_request_problem": None, "commit": None,
        "range": {"base": base, "head": head}, "commits": list_commits(repository, base, head),
        "commit_count": count_commits(repository, base, head),
    }


def collect_commit(repository: Path, remote: str, sha: str, iid: int | None) -> dict[str, Any]:
    if not has_commit(repository, sha):
        full_sha = find_full_sha(repository, sha)
        if not full_sha:
            raise ExpectedError(f"Commit {sha} is neither here nor in GitLab.")
        fetch_missing_commit(repository, remote, full_sha, full_sha)
    commit_range, is_first_commit = find_commit_range(repository, remote, sha)
    commit = {**read_commit(repository, commit_range["head"]), "is_first_commit": is_first_commit}
    merge_request, problem = None, None
    try:
        merge_request = find_merge_request_of_commit(repository, commit["sha"], iid)
    except GitlabError as error:
        problem = f"Could not read the merge request of this commit: {error}"
    return {
        "name": commit["short"], "merge_request": merge_request, "merge_request_problem": problem, "commit": commit,
        "range": commit_range, "commits": [], "commit_count": 0,
    }


def collect_change(argument: str) -> dict[str, Any]:
    repository = find_repository_root(Path.cwd())
    project = read_project(repository)
    target = parse_target(argument, project["web_url"])
    remote = find_remote(repository, project)
    change = (collect_commit(repository, remote, target["sha"], target.get("iid")) if "sha" in target
              else collect_merge_request(repository, remote, target["iid"]))
    files = list_changed_files(repository, **change["range"])
    if not files:
        raise ExpectedError("Nothing changed: there is nothing to show.")
    merge_request, commit = change["merge_request"], change["commit"]
    title = merge_request["title"] if merge_request else commit["title"]
    description = merge_request["description"] if merge_request else commit["body"]
    messages = "\n\n".join(f"{entry['title']}\n{entry['body']}" for entry in [commit, *change["commits"]] if entry)
    references = list_task_references(title, description, messages, project["web_url"])
    tasks = [read_task(repository, reference) for reference in references]
    return {**change, "repository": str(repository), "project": project, "tasks": tasks, "files": files}


def create_output_folder(name: str) -> Path:
    parent = Path.home() / "walkthroughs"
    parent.mkdir(exist_ok=True)
    for attempt in count(1):
        folder = parent / (name if attempt == 1 else f"{name}-{attempt}")
        try:
            folder.mkdir()
        except FileExistsError:
            continue
        (folder / "source").mkdir()
        return folder
    raise AssertionError("count() never ends")


def write_sources(changes: dict[str, Any]) -> Path:
    full_diff, places = build_full_diff(changes["files"])
    source = create_output_folder(changes["name"]) / "source"
    files = [{**{key: field for key, field in file.items() if key != "full_diff"}, **shorten_diff(file["full_diff"])}
             for file in changes["files"]]
    texts = {
        "changes.json": json.dumps({**changes, "files": files}, ensure_ascii=False, indent=2),
        "full.diff": full_diff,
        "brief.md": build_brief(changes, places),
    }
    for name, text in texts.items():
        (source / name).write_bytes(text.encode("utf-8", "replace"))
    shutil.copyfile(FORMAT_PATH, source / FORMAT_PATH.name)
    return source


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", nargs="*", help="merge request or commit: number, link or hash")
    options = parser.parse_args()
    try:
        changes = collect_change(" ".join(options.target))
    except ExpectedError as error:
        print(error, file=sys.stderr)
        return 1
    source = write_sources(changes)
    tasks = [task["name"] for task in changes["tasks"] if task["is_task"]]
    unread = [task["name"] for task in changes["tasks"] if "problem" in task]
    print(f"Folder: {source.parent}")
    print(f"Changed files: {len(changes['files'])}")
    print(f"Tasks: {', '.join(tasks) or 'none named'}")
    if changes["merge_request_problem"]:
        print(changes["merge_request_problem"])
    if unread:
        print(f"Could not be read: {', '.join(unread)}")
    print(f"Next, read {source / 'brief.md'} and map-format.md beside it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
