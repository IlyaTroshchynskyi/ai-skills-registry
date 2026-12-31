"""The short answer for the chat, and the check of report.md against assessment.json."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from common.results import read_json

from assess.charts import chart_errors
from assess.constants import HOLDS, Json
from assess.masking import mask_secrets
from assess.parts import files_of


def short(result: Json) -> Json:
    counts = Counter(finding["status"] for finding in result["findings"])
    bugs = result["bugs"]
    return {
        "system": result["system"],
        "scope_of_work": result["scope_of_work"],
        "components": {
            part["id"]: {
                "verdict": part["verdict"],
                "rework": part["rework"],
                "levels": {code: item["result"] for code, item in part["levels"].items()},
                "agents_note": part.get("agents_note"),
            }
            for part in result["components"]
        },
        "done_well": result["done_well"],
        "findings_by_status": dict(counts),
        "bugs": bugs if isinstance(bugs, str) else dict(Counter(bug["status"] for bug in bugs)),
        "possible_duplicates": result["possible_duplicates"],
        "merge_ignored": result["merge_ignored"],
        "review_files_unreadable": result["review_files_unreadable"],
        "dropped": [
            {"id": item.get("id"), "errors": item["errors"]}
            for item in [*result["findings"], *([] if isinstance(bugs, str) else bugs)]
            if item["status"] == "dropped"
        ],
    }


def summary_errors(summary: str, scope: Json) -> Json:
    """Compare the numbers of the summary with those that were counted."""
    code = scope["code_to_change"]["without_tests"]
    rows = list(code["rows"].values()) if code else []
    counts = {scope[when]["fixes"] for when in ("before_new_features", "can_wait")}
    counts |= {row[key] for row in rows for key in ("lines", "files")}
    if code:
        counts.add(code["lines"])
    else:
        counts |= {scope[when]["files"] for when in ("before_new_features", "can_wait")}
    # 61 742, 61,742 and 61.742 are the same number in different languages.
    plain = re.sub(r"(?<=\d)[ ,.'\u00a0\u202f](?=\d{3}(?!\d))", "", summary)
    found = lambda number: re.search(rf"(?<![\w.:-]){number}(?![\w:-])", plain) or f" {number} " in summary
    shares = {row["percent"] for row in rows if row["percent"] != "0"}
    percent = lambda text: re.search(rf"(?<![\d.,]){re.escape(text).replace(re.escape('.'), '[.,]')}(?!\d)", summary)
    return {
        "numbers_absent_from_the_summary": sorted(number for number in counts if number and not found(number)),
        "percents_absent_from_the_summary": sorted(text for text in shares if not percent(text)),
    }


def check_report(out: Path) -> Json:
    result, files = read_json(out / "assessment.json"), files_of(out)
    masked = mask_secrets(out, files)
    text = (out / "report.md").read_text(encoding="utf-8")
    everything = [*result["findings"], *(result["bugs"] if isinstance(result["bugs"], list) else [])]
    prefixes = {str(finding.get("id")).rsplit("-", 1)[0] for finding in everything}
    pattern = rf"\b(?:{'|'.join(map(re.escape, sorted(prefixes)))})-\d+\b"
    ids_in = lambda part: set(re.findall(pattern, part)) if prefixes else set()
    named = ids_in(text)
    before_ids = re.split(pattern, text, maxsplit=1)[0] if named else ""
    explained = set(re.findall(r"^\| *`?([\w-]+)`? *\|", before_ids, flags=re.MULTILINE))
    # Section 6 has to name what was dropped or rejected. The numbers of sections are the same in every language.
    elsewhere = ids_in(re.sub(r"^## 6\b.*?(?=^## \d|\Z)", "", text, flags=re.MULTILINE | re.DOTALL))
    status = {finding.get("id"): finding["status"] for finding in everything}
    broken = []
    for file, first, last in re.findall(r"`([\w./@+\- ]+\.?[\w-]+):(\d+)(?:[-–](\d+))?`", text):
        path = files.path(file)
        if not path:
            broken.append(f"{file}: no such file")
        elif int(last or first) > len(path.read_text(encoding="utf-8", errors="replace").splitlines()):
            broken.append(f"{file}:{last or first}: beyond the end of the file")
    summary = re.split(r"^## 1\b", text, maxsplit=1, flags=re.MULTILINE)[0]
    return {
        **summary_errors(summary, result["scope_of_work"]),
        **chart_errors(out, text, result["components"]),
        "found_but_absent": sorted(name for name, value in status.items() if value in HOLDS and name not in named),
        "unknown_ids": sorted(named - status.keys()),
        "codes_not_explained_at_the_start": sorted({name.rsplit("-", 1)[0] for name in named} - explained),
        "rejected_or_dropped_but_named": sorted(
            name for name in elsewhere if status.get(name) in {"rejected", "dropped"}
        ),
        "broken_places": sorted(set(broken)),
        "masked_in_files": masked,
    }
