"""Turn the output of each analyzer into hits: type, file and lines, never the value of a secret."""

from __future__ import annotations

import csv
import datetime
import io
import json
import subprocess
from pathlib import Path

from common.environment import clean_environment

from scan.model import Context, Hit, hit, json_part

UNPINNED = "packages without an exact version were not checked for vulnerabilities, so an empty result does not mean there are none"


def parse_gitleaks(context: Context, output: str) -> tuple[list[Hit], list[str]]:
    hits = []
    for item in json_part(output) or []:
        found = hit(
            "secret",
            item["RuleID"],
            context.relative(item["File"]),
            item["StartLine"],
            item.get("Description") or "secret",
            item["EndLine"],
        )
        hits.append(found)
    return hits, []


def parse_trivy(context: Context, output: str) -> tuple[list[Hit], list[str]]:
    hits = []
    for result in json_part(output).get("Results") or []:
        file = context.relative(result["Target"])
        for item in result.get("Secrets") or []:
            hits.append(
                hit("secret", item["RuleID"], file, item["StartLine"], item["Title"], item["EndLine"], item["Severity"])
            )
        for item in result.get("Misconfigurations") or []:
            if item.get("Status") == "FAIL":
                cause = item.get("CauseMetadata") or {}
                hits.append(
                    hit(
                        "configuration",
                        item["ID"],
                        file,
                        cause.get("StartLine"),
                        item["Title"],
                        cause.get("EndLine"),
                        item["Severity"],
                    )
                )
        for item in result.get("Vulnerabilities") or []:
            fixed = item.get("FixedVersion") or "none"
            hits.append(
                hit(
                    "vulnerability",
                    item["VulnerabilityID"],
                    file,
                    1,
                    f"{item['PkgName']} {item['InstalledVersion']}, fixed in {fixed}",
                    None,
                    item["Severity"],
                )
            )
        for item in result.get("Licenses") or []:
            hits.append(
                hit(
                    "licence",
                    item["Name"],
                    file,
                    1,
                    item.get("PkgName") or item.get("FilePath") or "",
                    None,
                    item["Severity"],
                )
            )
    return hits, [vulnerability_database_note(context), UNPINNED]


def vulnerability_database_note(context: Context) -> str:
    cache = Path.home() / ".cache" / "trivy"
    command = ["trivy", "version", "--quiet", "--format", "json", "--cache-dir", str(cache)]
    done = subprocess.run(
        command, capture_output=True, text=True, cwd=context.home, timeout=60, env=clean_environment(str(context.home))
    )
    try:
        updated = json_part(done.stdout)["VulnerabilityDB"]["UpdatedAt"][:10]
    except (ValueError, KeyError, TypeError):
        return "no vulnerability database is stored here, so known vulnerabilities were not checked"
    age = (datetime.date.today() - datetime.date.fromisoformat(updated)).days
    return f"vulnerability database of {updated}, {age} days old: anything newer is not in it"


def parse_osv(context: Context, output: str) -> tuple[list[Hit], list[str]]:
    hits = []
    for result in json_part(output).get("results") or []:
        file = context.relative(result["source"]["path"])
        for package in result.get("packages") or []:
            about = package["package"]
            for item in package.get("vulnerabilities") or []:
                hits.append(
                    hit(
                        "vulnerability",
                        item["id"],
                        file,
                        1,
                        f"{about['name']} {about['version']}: {item.get('summary', '')}",
                    )
                )
    return hits, [UNPINNED]


def parse_lizard(context: Context, output: str) -> tuple[list[Hit], list[str]]:
    hits = []
    for row in csv.reader(io.StringIO(output)):
        if len(row) >= 11 and row[0].isdigit():
            found = hit("size", "function", context.relative(row[6]), row[9], row[7], row[10])
            hits.append({**found, "code_lines": int(row[0]), "branches": int(row[1])})
    return sorted(hits, key=lambda item: (-item["code_lines"], -item["branches"])), []


def parse_jscpd(context: Context, _: str) -> tuple[list[Hit], list[str]]:
    report = context.home / "jscpd" / "jscpd-report.json"
    if not report.is_file():
        raise ValueError("the tool wrote no report")
    hits = []
    for pair in json.loads(report.read_text(encoding="utf-8"))["duplicates"]:
        one, two = pair["firstFile"], pair["secondFile"]
        other = f"same as {context.relative(two['name'])}:{two['start']}-{two['end']}"
        hits.append(hit("copy", pair["format"], context.relative(one["name"]), one["start"], other, one["end"]))
    return hits, []


def parse_ruff(context: Context, output: str) -> tuple[list[Hit], list[str]]:
    return [
        hit(
            "code",
            item["code"],
            context.relative(item["filename"]),
            item["location"]["row"],
            item["message"],
            item["end_location"]["row"],
        )
        for item in json_part(output)
    ], []


def parse_checkov(context: Context, output: str) -> tuple[list[Hit], list[str]]:
    data = json_part(output)
    hits, notes = [], []
    for block in data if isinstance(data, list) else [data]:
        results = block.get("results") or {}
        for item in results.get("failed_checks") or []:
            first, last = item["file_line_range"]
            hits.append(
                hit(
                    "configuration",
                    item["check_id"],
                    context.relative(item["file_path"]),
                    first,
                    f"{item['check_name']} ({item['resource']})",
                    last,
                    item.get("severity"),
                )
            )
        for item in results.get("skipped_checks") or []:
            notes.append(f"suppressed in the repository: {item['check_id']} {context.relative(item['file_path'])}")
    return hits, notes


def parse_hadolint(context: Context, output: str) -> tuple[list[Hit], list[str]]:
    return [
        hit(
            "configuration",
            item["code"],
            context.relative(item["file"]),
            item["line"],
            item["message"],
            None,
            item["level"],
        )
        for item in json_part(output)
    ], []


def parse_actionlint(context: Context, output: str) -> tuple[list[Hit], list[str]]:
    return [
        hit("pipeline", item["kind"], context.relative(item["filepath"]), item["line"], item["message"])
        for item in json_part(output) or []
    ], []


def parse_zizmor(context: Context, output: str) -> tuple[list[Hit], list[str]]:
    hits = []
    for item in json_part(output):
        places = item["locations"]
        place = next((one for one in places if one["symbolic"].get("kind") == "Primary"), places[0])
        area = place["concrete"]["location"]
        file = next(iter(place["symbolic"]["key"].values()))["verbatim_path"]
        hits.append(
            hit(
                "pipeline",
                item["ident"],
                context.relative(file),
                area["start_point"]["row"] + 1,
                item["desc"],
                area["end_point"]["row"] + 1,
                item["determinations"]["severity"],
            )
        )
    return hits, ["checks that need the network were left out"]


def parse_shellcheck(context: Context, output: str) -> tuple[list[Hit], list[str]]:
    return [
        hit(
            "script",
            f"SC{item['code']}",
            context.relative(item["file"]),
            item["line"],
            item["message"],
            item["endLine"],
            item["level"],
        )
        for item in json_part(output)["comments"]
    ], []
