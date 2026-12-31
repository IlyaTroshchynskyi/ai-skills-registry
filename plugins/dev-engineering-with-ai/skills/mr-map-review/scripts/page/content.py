"""The data of the page: the agent's texts joined with diffs, numbers, links and excerpts from git.

The keys are in camelCase because the script of the page reads them. Words of the interface live in the template.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote

from common.git import ExpectedError, count_lines, has_file_at, is_secret_file, is_unreadable_name, read_file_at
from page.checks import has_text, list_block_paths, list_blocks
from page.highlight import KINDS, list_diff_marks, list_marks
from page.layout import place_blocks

MAX_EXCERPT_LINES = 60
SHORT_SHA_LENGTH = 8
LAYER_COLORS = (
    {"color": "#4285F4", "bg": "rgba(66, 133, 244, 0.08)"},
    {"color": "#24C1E0", "bg": "rgba(36, 193, 224, 0.08)"},
    {"color": "#FBBC04", "bg": "rgba(251, 188, 4, 0.08)"},
    {"color": "#FF8A65", "bg": "rgba(255, 138, 101, 0.08)"},
    {"color": "#34A853", "bg": "rgba(52, 168, 83, 0.08)"},
    {"color": "#A142F4", "bg": "rgba(161, 66, 244, 0.08)"},
)


def build_file_url(changes: dict[str, Any], sha: str, path: str, line: int | None = None) -> str:
    anchor = f"#L{line}" if line else ""
    return f"{changes['project']['web_url']}/-/blob/{sha}/{quote(path)}{anchor}"


def build_labels(blocks: list[dict[str, Any]]) -> dict[str, str]:
    depths = {block["id"]: 1 for block in blocks if "label" not in block}
    while True:
        labels = {block["id"]: block.get("label") or "/".join(block["path"].split("/")[-depths[block["id"]]:])
                  for block in blocks}
        used = list(labels.values())
        repeated = [block["id"] for block in blocks if "label" not in block and used.count(labels[block["id"]]) > 1
                    and depths[block["id"]] < len(block["path"].split("/"))]
        if not repeated:
            return labels
        for block_id in repeated:
            depths[block_id] += 1


def mark_diff(changes: dict[str, Any], file: dict[str, Any]) -> list[list[int]]:
    if not file["diff"] or file["is_submodule"]:
        return []
    repository, commits = changes["repository"], changes["range"]
    old_path = file["old_path"] or file["path"]
    old_text = "" if file["status"] == "added" else read_file_at(repository, commits["base"], old_path)
    new_text = "" if file["status"] == "deleted" else read_file_at(repository, commits["head"], file["path"])
    return list_diff_marks(file["diff"], list_marks(old_text, old_path), list_marks(new_text, file["path"]))


def describe_changed_file(changes: dict[str, Any], file: dict[str, Any]) -> dict[str, Any]:
    sha = changes["range"]["base" if file["status"] == "deleted" else "head"]
    url = "" if is_unreadable_name(file["path"]) else build_file_url(changes, sha, file["path"])
    return {
        "path": file["path"], "oldPath": file["old_path"], "url": url,
        "status": file["status"], "added": file["added"], "deleted": file["deleted"],
        "withoutText": file["without_text"], "diff": file["diff"], "hiddenLines": file["hidden_lines"],
        "marks": mark_diff(changes, file),
    }


def read_excerpt(changes: dict[str, Any], block: dict[str, Any]) -> dict[str, Any] | None:
    if "lines" not in block:
        return None
    name = f'Block "{block["id"]}"'
    line_range = re.fullmatch(r"(\d+)(?:-(\d+))?", str(block["lines"]))
    if not line_range:
        raise ExpectedError(f'{name}: write lines as "24" or "24-38".')
    if is_secret_file(block["path"]):
        raise ExpectedError(f"{name}: the content of .env files is not shown, remove lines.")
    text = read_file_at(changes["repository"], changes["range"]["head"], block["path"])
    start, end = int(line_range[1]), int(line_range[2] or line_range[1])
    if not 1 <= start <= end <= count_lines(text) or end - start >= MAX_EXCERPT_LINES:
        raise ExpectedError(f"{name}: cannot take lines {block['lines']} of {block['path']}. The file has "
                            f"{count_lines(text)}, and at most {MAX_EXCERPT_LINES} in a row can be shown.")
    return {"from": start, "to": end, "text": "\n".join(text.split("\n")[start - 1:end]),
            "marks": list_marks(text, block["path"])[start - 1:end]}


def build_node(changes: dict[str, Any], block: dict[str, Any], layer_id: str, label: str) -> dict[str, Any]:
    files_by_path = {file["path"]: file for file in changes["files"]}
    changed_files = [files_by_path[path] for path in list_block_paths(block) if path in files_by_path]
    node = {"id": block["id"], "layer": layer_id, "label": label, "sub": block["sub"], "role": block["role"],
            "isGroup": "paths" in block, "isUnchanged": not changed_files}
    if changed_files:
        return {**node, "added": sum(file["added"] for file in changed_files),
                "deleted": sum(file["deleted"] for file in changed_files),
                "files": [describe_changed_file(changes, file) for file in changed_files]}
    head = changes["range"]["head"]
    if not has_file_at(changes["repository"], head, block["path"]):
        raise ExpectedError(f'Block "{block["id"]}": {block["path"]} is neither in the diff nor in commit {head}.')
    url = build_file_url(changes, head, block["path"])
    return {**node, "files": [{"path": block["path"], "url": url, "status": "unchanged"}],
            "excerpt": read_excerpt(changes, block)}


def build_mismatch(changes: dict[str, Any], mismatch: dict[str, Any]) -> dict[str, str]:
    text, path, line = (mismatch.get(field) for field in ("text", "path", "line"))
    shas = (changes["range"]["head"], changes["range"]["base"])
    sha = next((sha for sha in shas if has_text(path) and has_file_at(changes["repository"], sha, path)), None)
    if not has_text(text) or sha is None or type(line) is not int:
        raise ExpectedError(f'Mismatch "{text}": it needs text, the path of an existing file and the number line.')
    line_count = count_lines(read_file_at(changes["repository"], sha, path))
    if not 1 <= line <= line_count:
        raise ExpectedError(f'Mismatch "{text}": {path} has {line_count} lines, there is no line {line}.')
    return {"text": text, "place": f"{path}:{line}", "url": build_file_url(changes, sha, path, line)}


def build_links(changes: dict[str, Any]) -> list[dict[str, str]]:
    merge_request, commit = changes["merge_request"], changes["commit"]
    links = []
    if merge_request:
        links.append({"kind": "mergeRequest", "name": f"!{merge_request['iid']}", "url": merge_request["web_url"],
                      "title": merge_request["title"]})
    if commit:
        links.append({"kind": "commit", "name": commit["short"], "title": commit["title"],
                      "url": f"{changes['project']['web_url']}/-/commit/{commit['sha']}"})
    links += [{"kind": "task", "name": task["name"], "url": task["web_url"], "title": task["title"]}
              for task in changes["tasks"] if task["is_task"] and "problem" not in task]
    return links


def build_summary(changes: dict[str, Any]) -> dict[str, Any]:
    files, commit = changes["files"], changes["commit"]
    is_first_commit = bool(commit and commit["is_first_commit"])
    return {
        "project": changes["project"]["path"].split("/")[-1], "fileCount": len(files),
        "added": sum(file["added"] for file in files), "deleted": sum(file["deleted"] for file in files),
        "base": None if is_first_commit else changes["range"]["base"][:SHORT_SHA_LENGTH],
        "head": changes["range"]["head"][:SHORT_SHA_LENGTH],
    }


def build_page_data(code_map: dict[str, Any], changes: dict[str, Any]) -> dict[str, Any]:
    problems = []

    def keep_problem(build: Any, *arguments: Any) -> Any:
        try:
            return build(*arguments)
        except ExpectedError as error:
            problems.append(str(error))
            return None

    labels = build_labels(list_blocks(code_map))
    layers = [{"id": f"layer-{number}", "name": layer["name"], **LAYER_COLORS[(number - 1) % len(LAYER_COLORS)]}
              for number, layer in enumerate(code_map["layers"], 1)]
    nodes_by_layer = [
        [keep_problem(build_node, changes, block, page_layer["id"], labels[block["id"]]) for block in layer["blocks"]]
        for page_layer, layer in zip(layers, code_map["layers"], strict=True)]
    mismatches = [keep_problem(build_mismatch, changes, mismatch) for mismatch in code_map.get("mismatches", [])]
    if problems:
        raise ExpectedError("\n".join(problems))
    edges = [{**edge, "id": f"edge-{number}"} for number, edge in enumerate(code_map.get("edges", []), 1)]
    tasks = [task for task in changes["tasks"] if task["is_task"]]
    commit, merge_request = changes["commit"], changes["merge_request"]
    return {
        "subject": {"kind": "commit", "name": commit["short"]} if commit
        else {"kind": "mergeRequest", "name": f"!{merge_request['iid']}"},
        "title": code_map["title"],
        "summary": build_summary(changes),
        "links": build_links(changes),
        "taskCheck": {
            "read": [task["name"] for task in tasks if "problem" not in task],
            "unread": [task["name"] for task in tasks if "problem" in task],
            "mismatches": mismatches,
            "isMergeRequestUnread": bool(changes["merge_request_problem"]),
        },
        "markKinds": KINDS,
        "layers": layers,
        "nodes": place_blocks(nodes_by_layer),
        "edges": edges,
        "walkthrough": [
            {"title": step["title"], "text": step["text"], "activeNodes": step["blocks"],
             "activeEdges": [edge["id"] for edge in edges if {edge["from"], edge["to"]} <= set(step["blocks"])]}
            for step in code_map["steps"]],
    }
