"""Build the test repository from fixture.txt.

The secrets are made here from a fixed seed, so no file of this plugin holds a string that looks like a
working key. The defects are listed in expected.json, never in the repository that is built.
"""

from __future__ import annotations

import argparse
import os
import random
import shutil
import string
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIBRARY = "libs/labels/"
OF_INFRASTRUCTURE = ("deploy/", ".github/", ".env.production", "docker-compose.yml")
COUNTRIES = (
    "AT Austria|BE Belgium|BG Bulgaria|CH Switzerland|CY Cyprus|CZ Czechia|DE Germany|DK Denmark|EE Estonia"
    "|ES Spain|FI Finland|FR France|GB United Kingdom|GR Greece|HR Croatia|HU Hungary|IE Ireland|IS Iceland"
    "|IT Italy|LI Liechtenstein|LT Lithuania|LU Luxembourg|LV Latvia|MD Moldova|MT Malta|NL Netherlands"
    "|NO Norway|PL Poland|PT Portugal|RO Romania|SE Sweden|SI Slovenia|SK Slovakia|UA Ukraine"
)


def secrets() -> dict[str, str]:
    source = random.Random(20261224)

    def text(length: int) -> str:
        return "".join(source.choice(string.ascii_letters + string.digits) for _ in range(length))

    return {"DB_PASSWORD": text(20), "JWT_SECRET": text(40), "STRIPE_LIVE": text(24), "STRIPE_TEST": text(24)}


def country_table() -> str:
    rows = [entry.split(" ", 1) for entry in COUNTRIES.split("|")]
    body = "\n".join(f'    "{code}": "{name}",' for code, name in rows)
    return f"=== libs/labels/src/labels/country_codes.py\nCOUNTRY_NAMES = {{\n{body}\n}}"


def files() -> dict[str, str]:
    text = (HERE / "fixture.txt").read_text(encoding="utf-8").replace("@@COUNTRIES@@", country_table())
    for name, value in secrets().items():
        text = text.replace(f"@@{name}@@", value)
    result: dict[str, str] = {}
    for part in text.split("\n=== ") if text.startswith("=== ") else []:
        name, _, body = part.removeprefix("=== ").partition("\n")
        result[name.strip()] = body.rstrip("\n") + "\n" if body.strip() else ""
    return result


def build(target: Path, library_only: bool = False) -> None:
    if target.exists() and any(target.iterdir()):
        raise SystemExit(f"{target} is not empty")
    for name, body in files().items():
        if library_only and not name.startswith(LIBRARY):
            continue
        path = target / (name.removeprefix(LIBRARY) if library_only else name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
        if name.endswith(".sh"):
            path.chmod(0o755)
    identity = {
        "GIT_AUTHOR_NAME": "Dev",
        "GIT_AUTHOR_EMAIL": "dev@example.com",
        "GIT_COMMITTER_NAME": "Dev",
        "GIT_COMMITTER_EMAIL": "dev@example.com",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_SYSTEM": os.devnull,
        "PATH": os.environ["PATH"],
    }
    for command in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "Import Parcel Desk"]):
        subprocess.run(["git", *command], cwd=target, check=True, env=identity)


def build_two(target: Path) -> list[Path]:
    """Build the same system as two repositories: the application, and its infrastructure with the pipelines."""
    whole = target / "whole"
    build(whole)
    parts = [target / "parcel-app", target / "parcel-infra"]
    for part in parts:
        part.mkdir()
    for name in files():
        part = parts[name.startswith(OF_INFRASTRUCTURE)]
        (part / name).parent.mkdir(parents=True, exist_ok=True)
        (whole / name).rename(part / name)
    shutil.rmtree(whole)
    return parts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, help="an empty or absent folder")
    parser.add_argument(
        "--library-only", action="store_true", help="only the labels library: clean code, no infrastructure"
    )
    parser.add_argument("--split", action="store_true", help="two repositories: parcel-app and parcel-infra")
    options = parser.parse_args()
    if options.split:
        print(",".join(map(str, build_two(options.target))))
        return
    build(options.target, options.library_only)
    print(options.target)


if __name__ == "__main__":
    main()
