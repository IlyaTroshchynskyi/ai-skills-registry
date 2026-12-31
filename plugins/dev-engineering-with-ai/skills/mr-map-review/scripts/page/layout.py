# Copyright 2026 Google LLC
# Licensed under the Apache License, Version 2.0: see ../../LICENSE.
# Modified by Illia Troshchynskyi: computes the grid described in data-schema.md of the repo-walkthrough skill 1.0.0.
"""Coordinates of the blocks: layers from top to bottom, up to four blocks in a row."""

from __future__ import annotations

from typing import Any

LEFT = 194
RIGHT = 1178
TOP = 26
BLOCK_HEIGHT = 58
COLUMN_GAP = 22
ROW_GAP = 26
LAYER_GAP = 56
MIN_COLUMNS = 2
MAX_COLUMNS = 4
COMFORTABLE_ROWS = 6
LABEL_CHARACTER_WIDTH = 7.6
COUNTS_CHARACTER_WIDTH = 6.1
SUBTITLE_CHARACTER_WIDTH = 5.9
BLOCK_PADDING = 24


def compute_block_width(columns: int) -> int:
    return (RIGHT - LEFT - COLUMN_GAP * (columns - 1)) // columns


def compute_needed_width(block: dict[str, Any]) -> float:
    counts = "" if block["isUnchanged"] else f"+{block['added']} -{block['deleted']}"
    title = len(block["label"]) * LABEL_CHARACTER_WIDTH + len(counts) * COUNTS_CHARACTER_WIDTH + 10
    return max(title, len(block["sub"]) * SUBTITLE_CHARACTER_WIDTH) + BLOCK_PADDING


def pick_columns(blocks: list[dict[str, Any]]) -> int:
    needed_width = max(compute_needed_width(block) for block in blocks)
    fitting = (columns for columns in range(MAX_COLUMNS, MIN_COLUMNS, -1)
               if compute_block_width(columns) >= needed_width)
    return next(fitting, MIN_COLUMNS)


def count_rows(blocks: list[dict[str, Any]], columns: int) -> int:
    return -(-len(blocks) // columns)


def split_into_rows(blocks: list[dict[str, Any]], columns: int) -> list[list[dict[str, Any]]]:
    rows = []
    start = 0
    for rows_left in range(count_rows(blocks, columns), 0, -1):
        size = -(-(len(blocks) - start) // rows_left)
        rows.append(blocks[start:start + size])
        start += size
    return rows


def pick_layer_columns(layers: list[list[dict[str, Any]]]) -> list[int]:
    columns = [pick_columns(blocks) for blocks in layers]
    while sum(map(count_rows, layers, columns)) > COMFORTABLE_ROWS:
        growing = [index for index, blocks in enumerate(layers)
                   if count_rows(blocks, columns[index]) > 1 and columns[index] < MAX_COLUMNS]
        if not growing:
            break
        columns[max(growing, key=lambda index: count_rows(layers[index], columns[index]))] += 1
    return columns


def place_blocks(layers: list[list[dict[str, Any]]]) -> list[dict[str, Any]]:
    placed = []
    y = TOP
    for blocks, columns in zip(layers, pick_layer_columns(layers), strict=True):
        for row in split_into_rows(blocks, columns):
            width = compute_block_width(max(MIN_COLUMNS, min(columns, len(row))))
            row_width = len(row) * width + COLUMN_GAP * (len(row) - 1)
            start = LEFT + (RIGHT - LEFT - row_width) // 2
            placed += [{**block, "x": start + index * (width + COLUMN_GAP), "y": y, "w": width, "h": BLOCK_HEIGHT}
                       for index, block in enumerate(row)]
            y += BLOCK_HEIGHT + ROW_GAP
        y += LAYER_GAP - ROW_GAP
    return placed
