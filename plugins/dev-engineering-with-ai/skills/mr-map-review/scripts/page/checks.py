# Copyright 2026 Google LLC
# Licensed under the Apache License, Version 2.0: see ../../LICENSE.
# Modified by Illia Troshchynskyi: adapted from validateWalkthroughData of the repo-walkthrough skill 1.0.0.
"""What is wrong with map.json. Every check returns messages for the agent, all problems at once."""

from __future__ import annotations

from collections import Counter
from itertools import combinations
from typing import Any

MAX_LAYERS = 6
MAX_BLOCKS = 18
MIN_STEPS = 4
MAX_STEPS = 8


def has_text(field: Any) -> bool:
    return isinstance(field, str) and bool(field.strip())


def is_list_of(field: Any, kind: type) -> bool:
    return isinstance(field, list) and all(isinstance(entry, kind) for entry in field)


def list_blocks(code_map: dict[str, Any]) -> list[dict[str, Any]]:
    return [block for layer in code_map["layers"] for block in layer["blocks"]]


def list_block_paths(block: dict[str, Any]) -> list[str]:
    return block["paths"] if "paths" in block else [block["path"]]


def check_shape(code_map: Any) -> list[str]:
    if not isinstance(code_map, dict):
        return ["The map has to be an object with title, layers, edges, mismatches and steps."]
    problems = [f"{name} has to be a list of objects." for name in ("layers", "steps")
                if not is_list_of(code_map.get(name), dict)]
    problems += [f"{name} has to be a list of objects." for name in ("edges", "mismatches")
                 if name in code_map and not is_list_of(code_map[name], dict)]
    if problems:
        return problems
    problems += [f'Layer "{layer.get("name")}": blocks has to be a list of objects.' for layer in code_map["layers"]
                 if not is_list_of(layer.get("blocks"), dict)]
    problems += [f"Step {number}: blocks has to be a list of block ids."
                 for number, step in enumerate(code_map["steps"], 1) if not is_list_of(step.get("blocks"), str)]
    return problems


def check_block(block: dict[str, Any], layer_name: Any) -> list[str]:
    name = f'Block "{block.get("id") or block.get("path") or "without id"}" (layer "{layer_name}")'
    problems = [f"{name}: {field} is missing." for field in ("id", "sub", "role") if not has_text(block.get(field))]
    is_group = "paths" in block
    if is_group == ("path" in block):
        problems.append(f"{name}: needs exactly one of path (one file) and paths (several files).")
    elif is_group and not (is_list_of(block["paths"], str) and block["paths"]):
        problems.append(f"{name}: paths has to be a list of files.")
    elif not is_group and not has_text(block["path"]):
        problems.append(f"{name}: path is empty.")
    if (is_group or "label" in block) and not has_text(block.get("label")):
        problems.append(f"{name}: label is missing.")
    return problems


def check_layers(layers: list[dict[str, Any]]) -> list[str]:
    problems = []
    for layer in layers:
        if not has_text(layer.get("name")):
            problems.append("A layer has no name.")
        if not layer["blocks"]:
            problems.append(f'Layer "{layer.get("name")}" has no blocks.')
        for block in layer["blocks"]:
            problems += check_block(block, layer.get("name"))
    if len(layers) > MAX_LAYERS:
        problems.append(f"{len(layers)} layers, and the page holds {MAX_LAYERS}: join the close ones.")
    return problems


def check_blocks(blocks: list[dict[str, Any]], linked_ids: set[str], changed_paths: set[str]) -> list[str]:
    problems = [f'The id "{block_id}" belongs to several blocks.'
                for block_id, times in Counter(block["id"] for block in blocks).items() if times > 1]
    if len(blocks) > MAX_BLOCKS:
        problems.append(f"{len(blocks)} blocks, and the page holds {MAX_BLOCKS}: "
                        "gather the secondary files into blocks with paths.")
    for block in blocks:
        if "path" in block and block["path"] not in changed_paths and block["id"] not in linked_ids:
            problems.append(f'Block "{block["id"]}": the file did not change and nothing links to it. '
                            "Remove it or add an edge.")
        problems += [f'Block "{block["id"]}": {path} is not in the diff, and paths takes only changed files.'
                     for path in block.get("paths", []) if path not in changed_paths]
    return problems


def check_coverage(blocks: list[dict[str, Any]], changed_paths: list[str]) -> list[str]:
    places: dict[str, list[str]] = {}
    for block in blocks:
        for path in list_block_paths(block):
            places.setdefault(path, []).append(block["id"])
    return [
        *(f"A file of the diff is not on the graph: {path}" for path in changed_paths if path not in places),
        *(f"{path} stands in several blocks: {', '.join(ids)}" for path, ids in places.items() if len(ids) > 1),
    ]


def check_edges(edges: list[dict[str, Any]], block_ids: list[str]) -> list[str]:
    problems = []
    pairs = []
    for edge in edges:
        ends = [edge.get("from"), edge.get("to")]
        name = f"Edge {ends[0]} -> {ends[1]}"
        problems += [f'{name}: there is no block "{end}".' for end in ends if end not in block_ids]
        problems += [f"{name}: {field} is missing." for field in ("label", "detail") if not has_text(edge.get(field))]
        if ends[0] == ends[1]:
            problems.append(f"{name}: it links a block to itself.")
        pair = sorted(map(str, ends))
        if pair in pairs:
            problems.append(f"{name}: another edge links the same two blocks, and one would lie under the other. "
                            "Join them into one edge.")
        pairs.append(pair)
    return problems


def check_steps(steps: list[dict[str, Any]], block_ids: list[str]) -> list[str]:
    problems = [] if steps else ["The story has no steps."]
    for number, step in enumerate(steps, 1):
        problems += [f"Step {number}: {field} is missing." for field in ("title", "text")
                     if not has_text(step.get(field))]
        problems += [f'Step {number}: there is no block "{block_id}".' for block_id in step["blocks"]
                     if block_id not in block_ids]
        if not step["blocks"]:
            problems.append(f"Step {number}: it names no blocks.")
    if len(steps) > MAX_STEPS:
        problems.append(f"{len(steps)} steps, and there should be {MAX_STEPS} at most.")
    return problems


def check_map(code_map: Any, changes: dict[str, Any]) -> list[str]:
    problems = check_shape(code_map)
    if problems:
        return problems
    problems = [] if has_text(code_map.get("title")) else ["title is missing."]
    has_read_task = any(task["is_task"] and "problem" not in task for task in changes["tasks"])
    if has_read_task and "mismatches" not in code_map:
        problems.append("mismatches is missing: compare the change with its task. "
                        "If they agree, give an empty list [].")
    layer_problems = check_layers(code_map["layers"])
    changed_paths = [file["path"] for file in changes["files"]]
    if layer_problems:
        return problems + layer_problems
    blocks = list_blocks(code_map)
    edges = code_map.get("edges", [])
    block_ids = [block["id"] for block in blocks]
    linked_ids = {end for edge in edges for end in (edge.get("from"), edge.get("to")) if isinstance(end, str)}
    return [
        *problems,
        *check_blocks(blocks, linked_ids, set(changed_paths)),
        *check_coverage(blocks, changed_paths),
        *check_edges(edges, block_ids),
        *check_steps(code_map["steps"], block_ids),
    ]


def list_notes(code_map: dict[str, Any], changes: dict[str, Any]) -> list[str]:
    notes = []
    steps = code_map["steps"]
    if len(steps) < MIN_STEPS <= len(changes["files"]):
        notes.append(f"Steps: {len(steps)}. Usually {MIN_STEPS} to {MAX_STEPS} are needed.")
    told_ids = {block_id for step in steps for block_id in step["blocks"]}
    untold = [block["id"] for block in list_blocks(code_map) if block["id"] not in told_ids]
    if untold:
        notes.append(f"No step mentions: {', '.join(untold)}.")
    return notes


def check_overlaps(blocks: list[dict[str, Any]]) -> list[str]:
    return [f'Blocks "{left["id"]}" and "{right["id"]}" overlap.' for left, right in combinations(blocks, 2)
            if left["x"] < right["x"] + right["w"] and right["x"] < left["x"] + left["w"]
            and left["y"] < right["y"] + right["h"] and right["y"] < left["y"] + left["h"]]
