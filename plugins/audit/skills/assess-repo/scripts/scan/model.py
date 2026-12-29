"""What an analyzer is to the scanner: the context of a run, the description of a tool and one hit."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Context:
    repo: Path
    home: Path
    entries: list[dict[str, Any]]
    skipped: list[str]
    git: dict[str, Any]
    timeout: float
    prefix: list[str] = field(default_factory=list)

    def names(self, test: Callable[[dict[str, Any]], bool]) -> list[str]:
        return [entry["file"] for entry in self.entries if test(entry)]

    def paths(self, names: Iterable[str]) -> list[str]:
        return [str(self.repo / name) for name in names]

    def relative(self, name: str) -> str:
        text = str(name).replace("\\", "/")
        root = str(self.repo) + "/"
        return text.removeprefix(root).removeprefix("./").lstrip("/")


Hit = dict[str, Any]


@dataclass
class Tool:
    name: str
    finds: str
    binary: str
    version: list[str]
    targets: Callable[[Context], list[str]]
    command: Callable[[Context, list[str]], list[str]]
    parse: Callable[[Context, str], tuple[list[Hit], list[str]]]
    good_codes: tuple[int, ...] = (0,)
    environment: Callable[[], dict[str, str]] = dict


def hit(kind: str, rule: str, file: str, line: Any, text: str, end: Any = None, severity: str | None = None) -> Hit:
    first = max(1, int(line or 1))
    return {
        "kind": kind,
        "rule": rule,
        "file": file,
        "line": first,
        "end": max(first, int(end or first)),
        "tool_severity": severity,
        "text": " ".join(str(text).split())[:300],
    }


def json_part(output: str) -> Any:
    start = min((position for position in (output.find("["), output.find("{")) if position >= 0), default=-1)
    if start < 0:
        raise ValueError("the tool printed no JSON")
    return json.JSONDecoder().raw_decode(output[start:])[0]
