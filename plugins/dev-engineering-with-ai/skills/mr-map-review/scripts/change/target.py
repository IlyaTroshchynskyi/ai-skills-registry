"""What the person asked for: a merge request or a commit of this project."""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

from common.git import ExpectedError

USAGE = ("Give the number of a merge request (269), a link to a merge request, a link to a commit "
         "or its hash (7 characters or more).")
LINK = re.compile(r"(https?://[^\s?#]+?)(?:/-)?/(?:merge_requests/(\d+)|commits?/([0-9a-f]{7,40}))(?:[/?#].*)?",
                  re.IGNORECASE)


def normalize_address(url: str) -> str:
    return re.sub(r"^https?://", "", url.lower()).rstrip("/")


def parse_target(argument: str, project_url: str) -> dict[str, int | str]:
    target = argument.strip()
    if re.fullmatch(r"!?\d{1,6}", target):
        return {"iid": int(target.removeprefix("!"))}
    if re.fullmatch(r"[0-9a-fA-F]{7,40}", target):
        return {"sha": target.lower()}
    link = LINK.fullmatch(target)
    if not link:
        raise ExpectedError(f'Cannot tell what to show: "{target}". {USAGE}')
    link_project, iid, sha = link.groups()
    if normalize_address(link_project) != normalize_address(project_url):
        raise ExpectedError(f"The link leads to another project: {link_project}\nThis repository: {project_url}\n"
                            "Run the skill from the folder of the project that the link leads to.")
    if not iid:
        return {"sha": sha.lower()}
    # The tab "Commits" of a merge request gives links to one commit in this form.
    commit_id = parse_qs(urlsplit(target).query).get("commit_id", [""])[0]
    if re.fullmatch(r"[0-9a-fA-F]{7,40}", commit_id):
        return {"iid": int(iid), "sha": commit_id.lower()}
    return {"iid": int(iid)}
