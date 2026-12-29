"""Find values of secrets in the reported lines and mask them in every file that the assessment wrote."""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

from common.results import read_json

from assess.answers import read_result
from assess.constants import MASKED, ORDINARY_NAME, SECRET_SIGNS
from assess.parts import Files, line_range

# postgres or password: a word that also stands in ordinary sentences.
PLAIN_WORD = re.compile(r"([a-z]+|[A-Z]?[a-z]+|[A-Z]+)")
LONG_WORD = 16
CODE = re.compile(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*)+|[A-Z]+(_[A-Z]+)+")
KEY_BLOCK = re.compile(r"\s*([A-Za-z0-9+/]{16,}={0,2})\s*")
NAMED = re.compile(r"([\w.-]+)[\"']?\s*[:=]\s*[\"']?([^\s\"'`,;(){}\[\]]+)(?![\w.]*\()")


def reported_lines(out: Path, files: Files) -> Iterator[tuple[str, bool]]:
    """Return the lines with secrets, and whether a scanner reported them or only an agent."""
    places: dict[tuple[str, int, int], bool] = {}
    for path in (out / "agents").glob("*.json"):
        for finding in (read_result(out, path.stem) or {}).get("findings") or []:
            if SECRET_SIGNS & set(finding.get("signs") or []):
                for item in finding.get("evidence") or []:
                    span = line_range(item.get("lines"))
                    if span and item.get("file"):
                        places[(item["file"], *span)] = False
    if (out / "scan.json").is_file():
        places |= {
            (hit["file"], hit["line"], hit["end"]): True
            for hit in read_json(out / "scan.json")["hits"]
            if hit["kind"] == "secret"
        }
    for (file, first, last), by_scanner in places.items():
        path = files.path(file)
        if path:
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[first - 1 : last]:
                yield line, by_scanner


def values_in(line: str, by_scanner: bool = False) -> set[str]:
    """Return what may be a secret. On a line that a scanner reported, a name or a word without digits counts too."""
    found = set(re.findall(r"://[^:/\s]*:([^@/\s]+)@", line))
    _, separator, right = line.partition("=") if "=" in line else line.partition(":")
    if separator:
        found |= {
            text for text in re.findall(r"[^\s\"'`,;(){}\[\]]+", right) if re.search(r"\d", text) and "://" not in text
        }
    found |= set(re.findall(r"[\"']([^\"'\s]*\d[^\"'\s]*)[\"']", line))
    if by_scanner:
        found |= {value for _, value in NAMED.findall(line) if "://" not in value and not CODE.fullmatch(value)}
        found |= set(KEY_BLOCK.fullmatch(line).groups()) if KEY_BLOCK.fullmatch(line) else set()
        found = {text for text in found if len(text) >= LONG_WORD or not PLAIN_WORD.fullmatch(text)}
    ordinary = r"\$\{.*|[\d.:/-]+" if by_scanner else r"[A-Z0-9_]+|\$\{.*|[\d.:/-]+"
    return {
        text
        for text in found
        if len(text) >= 8 and not re.fullmatch(ordinary, text) and (by_scanner or not ORDINARY_NAME.fullmatch(text))
    }


def masks(line: str, by_scanner: bool) -> Iterator[re.Pattern[str]]:
    """Return what to replace. The first group of a pattern, if it has one, stays."""
    for value in values_in(line, by_scanner):
        # A value with digits may stand inside a longer text. One without must not hit parts of other words.
        edge = "" if re.search(r"\d", value) else r"(?![A-Za-z0-9_])"
        yield re.compile(("(?<![A-Za-z0-9_])" if edge else "") + re.escape(value) + edge)
    for name, value in NAMED.findall(line) if by_scanner else []:
        if len(value) < LONG_WORD and PLAIN_WORD.fullmatch(value):
            quote = r"\\?[\"']?"
            yield re.compile(rf"({re.escape(name)}{quote}\s*[:=]\s*{quote}){value}(?![A-Za-z0-9_])")


def written_files(out: Path) -> Iterator[Path]:
    for path in out.rglob("*"):
        if path.is_file() and path.suffix in {".json", ".md", ".txt"}:
            yield path


def mask_secrets(out: Path, files: Files) -> list[str]:
    patterns = {pattern for line, by_scanner in reported_lines(out, files) for pattern in masks(line, by_scanner)}
    ordered = sorted(patterns, key=lambda pattern: (-len(pattern.pattern), pattern.pattern))
    touched = []
    for path in written_files(out):
        text = path.read_text(encoding="utf-8")
        clean = text
        for pattern in ordered:
            clean = pattern.sub(lambda match: (match.group(1) if match.re.groups else "") + MASKED, clean)
        if clean != text:
            path.write_text(clean, encoding="utf-8")
            touched.append(path.relative_to(out).as_posix())
    return touched
