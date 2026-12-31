"""GitLab through `glab api`, only with GET."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

from common.git import ExpectedError

REQUEST_TIMEOUT_SECONDS = 60
MAX_REFERENCES = 8
MAX_DISTANCE = 300
TASK_KEYWORD = re.compile(
    r"\b(?:relate[sd]?(?: to)?|clos(?:e[sd]?|ing)|fix(?:e[sd]|ing)?|resolv(?:e[sd]?|ing)|implement(?:s|ed|ing)?"
    r"|part of|refs?|issue|task)\b[\s:*_]*\[?\Z", re.IGNORECASE)
# What stands between two tasks of one list: "#5, #6 and #7", "[#5](link), [#6](link)".
LIST_GAP = re.compile(r"(?:[#?][^\s,)\]]*)?(?:\]\([^)\s]*)?[\s,)*_+]*(?:and\s+)?\[?", re.IGNORECASE)
REFERENCE = re.compile(
    r"(?P<link_project>https?://[^\s)>\]]{1,300}?)/-/(?:issues|work_items)/(?P<link_iid>\d+)"
    r"|(?<![\w&/#.-])(?P<project>(?:[\w.-]+/)+[\w.-]+)?#(?P<iid>\d+)\b")
# Blocks of code, HTML comments and code inside a line: a number there names no task.
NOT_PROSE = re.compile(
    r"^[ \t>*+-]*(?P<fence>`{3,}|~{3,})[^`\n]*\n.*?(?:^[ \t>]*(?P=fence)|\Z)"
    r"|<!--.*?(?:-->|\Z)"
    r"|(?<!`)(?P<ticks>`+)(?!`)[^\n]{1,1000}?(?<!`)(?P=ticks)(?!`)", re.DOTALL | re.MULTILINE)


class GitlabError(Exception):
    pass


def ask_gitlab(repository: Path, endpoint: str) -> Any:
    try:
        answer = subprocess.run(["glab", "api", "--method", "GET", endpoint], cwd=repository, check=True,
                                capture_output=True, stdin=subprocess.DEVNULL, timeout=REQUEST_TIMEOUT_SECONDS)
        return json.loads(answer.stdout)
    except FileNotFoundError:
        raise GitlabError("the command glab is not installed") from None
    except subprocess.TimeoutExpired:
        raise GitlabError(f"no answer in {REQUEST_TIMEOUT_SECONDS} seconds") from None
    except subprocess.CalledProcessError as error:
        message = error.stderr.decode("utf-8", "replace").strip()
        raise GitlabError(message.split("\n")[-1] or f"glab stopped with code {error.returncode}") from None
    except json.JSONDecodeError:
        raise GitlabError("the answer is not JSON") from None


def require_answer(repository: Path, endpoint: str, subject: str) -> Any:
    try:
        return ask_gitlab(repository, endpoint)
    except GitlabError as error:
        raise ExpectedError(f"Cannot read {subject}: {error}\nCheck the sign-in: glab auth status") from None


def read_project(repository: Path) -> dict[str, str]:
    project = require_answer(repository, "projects/:id", "the project in GitLab")
    return {"path": project["path_with_namespace"], "web_url": project["web_url"]}


def read_merge_request(repository: Path, iid: int) -> dict[str, Any]:
    return pick_fields(require_answer(repository, f"projects/:id/merge_requests/{iid}", f"merge request !{iid}"))


def pick_fields(answer: dict[str, Any]) -> dict[str, Any]:
    commits = answer.get("diff_refs") or {}
    return {
        "iid": answer["iid"], "title": answer["title"], "state": answer["state"], "web_url": answer["web_url"],
        "description": answer.get("description") or "", "base": commits.get("base_sha"),
        "head": commits.get("head_sha"),
    }


def find_merge_request_of_commit(repository: Path, sha: str, iid: int | None) -> dict[str, Any] | None:
    """The merge request that the link named, or the one that GitLab knows for the commit."""
    if iid is None:
        answers = ask_gitlab(repository, f"projects/:id/repository/commits/{sha}/merge_requests")
        if not answers:
            return None
        iid = next((answer for answer in answers if answer["state"] == "merged"), answers[0])["iid"]
    return pick_fields(ask_gitlab(repository, f"projects/:id/merge_requests/{iid}"))


def find_full_sha(repository: Path, sha: str) -> str | None:
    try:
        return ask_gitlab(repository, f"projects/:id/repository/commits/{sha}")["id"]
    except GitlabError:
        return None


def parse_reference(match: re.Match[str], project_url: str) -> tuple[str | None, int] | None:
    if not match["link_project"]:
        return match["project"], int(match["iid"])
    address = urlsplit(project_url)
    host = f"{address.scheme}://{address.netloc}/"
    if not match["link_project"].startswith(host):
        return None
    is_this_project = match["link_project"].lower() == project_url.lower()
    return None if is_this_project else match["link_project"].removeprefix(host), int(match["link_iid"])


def find_references(text: str, project_url: str) -> dict[str, dict[str, Any]]:
    # "#5/#6" is a list too, but a number right after a slash usually belongs to an address.
    prose = re.sub(r"(#\d+)/(?=#\d)", r"\1, ", NOT_PROSE.sub(" ", text))
    references: dict[str, dict[str, Any]] = {}
    list_end = None
    for match in REFERENCE.finditer(prose):
        start = match.start()
        is_task = bool(TASK_KEYWORD.search(prose, max(0, start - MAX_DISTANCE), start))
        if list_end is not None and start - list_end <= MAX_DISTANCE:
            is_task = is_task or bool(LIST_GAP.fullmatch(prose, list_end, start))
        list_end = match.end() if is_task else None
        parsed = parse_reference(match, project_url)
        if parsed is None:
            continue
        project, iid = parsed
        name = f"{project or ''}#{iid}"
        reference = references.setdefault(name, {"name": name, "project": project, "iid": iid, "is_task": False})
        reference["is_task"] = reference["is_task"] or is_task
    return references


def list_task_references(title: str, description: str, messages: str, project_url: str) -> list[dict[str, Any]]:
    """The tasks first, then the mentions. The messages of the commits count when the description names no task."""
    in_title = {name: {**reference, "is_task": True} for name, reference in find_references(title, project_url).items()}
    found = in_title | find_references(description, project_url) | in_title
    if not any(reference["is_task"] for reference in found.values()):
        in_commits = find_references(messages, project_url)
        named = {name: reference for name, reference in in_commits.items() if reference["is_task"]}
        found = {**found, **named} if named or found else in_commits
    if not any(reference["is_task"] for reference in found.values()):
        found = {name: {**reference, "is_task": True} for name, reference in found.items()}
    return sorted(found.values(), key=lambda reference: not reference["is_task"])[:MAX_REFERENCES]


def read_task(repository: Path, reference: dict[str, Any]) -> dict[str, Any]:
    project = quote(reference["project"], safe="") if reference["project"] else ":id"
    try:
        answer = ask_gitlab(repository, f"projects/{project}/issues/{reference['iid']}")
    except GitlabError as error:
        return {**reference, "problem": str(error)}
    return {**reference, "title": answer["title"], "state": answer["state"], "web_url": answer["web_url"],
            "description": answer.get("description") or ""}
