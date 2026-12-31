"""The analyzers that run when they are installed: what each one checks, how it is called and how its output is read."""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from pathlib import Path

from scan.model import Context, Tool
from scan.parsers import (
    parse_actionlint,
    parse_checkov,
    parse_gitleaks,
    parse_hadolint,
    parse_jscpd,
    parse_lizard,
    parse_osv,
    parse_ruff,
    parse_shellcheck,
    parse_trivy,
    parse_zizmor,
)
from scan.patterns import NOT_SOURCE, SKIPPED_FOLDERS


def everything(context: Context) -> list[str]:
    return ["."] if context.entries else []


def by_language(*languages: str) -> Callable[[Context], list[str]]:
    return lambda context: context.names(
        lambda entry: entry.get("language") in languages and not entry.get("generated")
    )


def by_name(pattern: str) -> Callable[[Context], list[str]]:
    compiled = re.compile(pattern, re.IGNORECASE)
    return lambda context: context.names(lambda entry: bool(compiled.search(entry["file"])))


def source_files(context: Context) -> list[str]:
    return context.names(
        lambda entry: (
            entry["kind"] in {"source", "infrastructure"}
            and not entry.get("generated")
            and entry.get("language") not in {None, "SQL", "Shell"} | NOT_SOURCE
        )
    )


def gitleaks_command(context: Context, _: list[str]) -> list[str]:
    settings = context.home / "gitleaks.toml"
    settings.write_text("[extend]\nuseDefault = true\n", encoding="utf-8")
    return [
        "gitleaks",
        "dir",
        str(context.repo),
        "--config",
        str(settings),
        "--redact",
        "--ignore-gitleaks-allow",
        "--no-banner",
        "--exit-code",
        "0",
        "--report-format",
        "json",
        "--report-path",
        "/dev/stdout",
    ]


def osv_environment() -> dict[str, str]:
    """Name the user's folder of databases. In the empty home of the run the tool would not find them."""
    name = "OSV_SCANNER_LOCAL_DB_CACHE_DIRECTORY"
    cache = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return {name: os.environ.get(name) or cache}


def trivy_command(context: Context, _: list[str]) -> list[str]:
    cache = Path.home() / ".cache" / "trivy"
    # Without a stored database trivy stops at `vuln` before any other scanner runs.
    known = ["vuln"] if (cache / "db" / "metadata.json").is_file() else []
    command = [
        "trivy",
        "fs",
        "--quiet",
        "--format",
        "json",
        "--scanners",
        ",".join([*known, "misconfig", "secret", "license"]),
        "--offline-scan",
        "--skip-db-update",
        "--skip-java-db-update",
        "--skip-check-update",
        "--skip-version-check",
        "--disable-telemetry",
        "--timeout",
        f"{int(context.timeout)}s",
    ]
    if cache.is_dir():
        command += ["--cache-dir", str(cache)]
    for folder in context.skipped:
        command += ["--skip-dirs", folder.rstrip("/")]
    return [*command, str(context.repo)]


def jscpd_command(context: Context, _: list[str]) -> list[str]:
    settings = context.home / "jscpd.json"
    settings.write_text("{}", encoding="utf-8")
    ignored = ",".join(f"**/{folder}/**" for folder in sorted(SKIPPED_FOLDERS))
    return [
        "jscpd",
        "--config",
        str(settings),
        "--silent",
        "--no-gitignore",
        "--reporters",
        "json",
        "--output",
        str(context.home / "jscpd"),
        "--ignore",
        ignored,
        str(context.repo),
    ]


def checkov_command(context: Context, _: list[str]) -> list[str]:
    settings = context.home / "checkov.yaml"
    settings.write_text("{}\n", encoding="utf-8")
    command = [
        "checkov",
        "-d",
        str(context.repo),
        "--config-file",
        str(settings),
        "--skip-download",
        "--compact",
        "--quiet",
        "--soft-fail",
        "-o",
        "json",
        "--skip-framework",
        "secrets",
        "sca_package",
        "sca_image",
    ]
    for folder in context.skipped:
        command += ["--skip-path", re.escape(folder.rstrip("/"))]
    return command


def hadolint_command(context: Context, targets: list[str]) -> list[str]:
    settings = context.home / "hadolint.yaml"
    settings.write_text("{}\n", encoding="utf-8")
    return [
        "hadolint",
        "--config",
        str(settings),
        "--disable-ignore-pragma",
        "--no-fail",
        "-f",
        "json",
        *context.paths(targets),
    ]


def actionlint_command(context: Context, targets: list[str]) -> list[str]:
    settings = context.home / "actionlint.yaml"
    settings.write_text("{}\n", encoding="utf-8")
    return [
        "actionlint",
        "-config-file",
        str(settings),
        "-shellcheck=",
        "-pyflakes=",
        "-format",
        "{{json .}}",
        *context.paths(targets),
    ]


PYTHON_RULES = "E722,BLE001,S110,S112,S113,S301,S324,S501,S602,S605,S608"
WORKFLOWS = r"(^|/)\.github/workflows/[^/]+\.ya?ml$"
TOOLS = [
    Tool(
        "gitleaks",
        "secrets in files",
        "gitleaks",
        ["version"],
        everything,
        gitleaks_command,
        parse_gitleaks,
    ),
    Tool(
        "trivy",
        "secrets in files, known vulnerabilities, configuration, licences",
        "trivy",
        ["--version"],
        everything,
        trivy_command,
        parse_trivy,
    ),
    Tool(
        "osv-scanner",
        "known vulnerabilities",
        "osv-scanner",
        ["--version"],
        everything,
        lambda context, _: [
            "osv-scanner",
            "scan",
            "source",
            "-r",
            "--offline",
            "--format",
            "json",
            "--config",
            os.devnull,
            str(context.repo),
        ],
        parse_osv,
        (0, 1),
        osv_environment,
    ),
    Tool(
        "lizard",
        "size and branches of functions",
        "lizard",
        ["--version"],
        source_files,
        lambda context, targets: ["lizard", "--csv", *context.paths(targets)],
        parse_lizard,
        (0, 1),
    ),
    Tool("jscpd", "copied code", "jscpd", ["--version"], source_files, jscpd_command, parse_jscpd),
    Tool(
        "ruff",
        "swallowed errors, calls without a timeout, queries built from text",
        "ruff",
        ["--version"],
        by_language("Python"),
        lambda context, targets: [
            "ruff",
            "check",
            "--isolated",
            "--ignore-noqa",
            "--no-cache",
            "--no-respect-gitignore",
            "--exit-zero",
            "--output-format",
            "json",
            "--select",
            PYTHON_RULES,
            *context.paths(targets),
        ],
        parse_ruff,
    ),
    Tool(
        "checkov",
        "configuration of infrastructure and CI",
        "checkov",
        ["--version"],
        lambda context: context.names(lambda entry: entry["kind"] == "infrastructure"),
        checkov_command,
        parse_checkov,
    ),
    Tool(
        "hadolint",
        "Dockerfile",
        "hadolint",
        ["--version"],
        by_name(r"(^|/)(Dockerfile[^/]*|[^/]+\.dockerfile|Containerfile)$"),
        hadolint_command,
        parse_hadolint,
    ),
    Tool(
        "actionlint",
        "errors in GitHub workflows",
        "actionlint",
        ["-version"],
        by_name(WORKFLOWS),
        actionlint_command,
        parse_actionlint,
        (0, 1),
    ),
    Tool(
        "zizmor",
        "security of GitHub workflows",
        "zizmor",
        ["--version"],
        by_name(WORKFLOWS),
        lambda context, targets: [
            "zizmor",
            "--offline",
            "--no-config",
            "--no-ignores",
            "--no-exit-codes",
            "--format",
            "json-v1",
            *context.paths(targets),
        ],
        parse_zizmor,
    ),
    Tool(
        "shellcheck",
        "shell scripts",
        "shellcheck",
        ["--version"],
        by_language("Shell"),
        lambda context, targets: ["shellcheck", "--norc", "-f", "json1", *context.paths(targets)],
        parse_shellcheck,
        (0, 1),
    ),
]
