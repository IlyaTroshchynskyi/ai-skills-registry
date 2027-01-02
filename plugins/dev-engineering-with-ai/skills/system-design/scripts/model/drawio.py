"""Hands the Mermaid files to the converter of the official draw.io plugin, which the user installs separately.

Its code is under the AGPL, so it is called where it lies and never copied here.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from model.errors import ExpectedError
from model.wording import GENERATED

CONVERTER = "skills/drawio/scripts/mermaid-to-drawio.js"
TIMEOUT_SECONDS = 180
RECORD = "converted.json"
INSTALL_HINT = """The draw.io plugin is not installed. To get .drawio files, the user runs:
  claude plugin marketplace add jgraph/drawio-mcp
  claude plugin install drawio@drawio
The Mermaid files are ready without it, and draw.io opens them too: Arrange > Insert > Mermaid."""


def read_version(path: Path) -> tuple[int, ...]:
    return tuple(int(number) for number in re.findall(r"\d+", path.name))


def find_converter() -> Path:
    settings = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    versions = [folder for folder in settings.glob("plugins/cache/drawio/drawio/*") if (folder / CONVERTER).is_file()]
    if not versions:
        raise ExpectedError(INSTALL_HINT)
    return max(versions, key=read_version) / CONVERTER


def convert(files: list[Path]) -> str:
    converter = find_converter()
    node = shutil.which("node")
    if not node:
        raise ExpectedError("The converter needs Node.js 18 or later, and there is no node here.")
    try:
        run = subprocess.run([node, str(converter), *map(str, files)], capture_output=True, text=True,
                             timeout=TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        raise ExpectedError(f"The converter did not finish in {TIMEOUT_SECONDS} seconds.") from None
    output = (run.stdout + run.stderr).strip()
    if run.returncode:
        raise ExpectedError(f"The converter stopped with code {run.returncode}:\n{output}")
    return output


def hash_text(file: Path) -> str:
    return hashlib.sha256(file.read_text(encoding="utf-8").encode()).hexdigest() if file.exists() else ""


def read_record(folder: Path) -> dict[str, dict[str, str]]:
    """What the last conversion read and wrote, by the name of the diagram. Git keeps no times of files."""
    try:
        return json.loads((folder / RECORD).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def list_changed(folder: Path) -> list[Path]:
    """Our diagrams without a drawing, and those that differ from what their drawing was made of."""
    record = read_record(folder)
    ours = [file for file in sorted(folder.glob("*.mmd")) if GENERATED in file.read_text(encoding="utf-8")]
    return [file for file in ours if not file.with_suffix(".drawio").exists()
            or record.get(file.stem, {}).get("mermaid") != hash_text(file)]


def remember(folder: Path, files: list[Path]) -> None:
    record = read_record(folder) | {file.stem: {"mermaid": hash_text(file),
                                                "drawing": hash_text(file.with_suffix(".drawio"))} for file in files}
    (folder / RECORD).write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def convert_changed(folder: Path) -> str:
    """Draw what changed. A drawing that a person worked on is never overwritten."""
    record, files = read_record(folder), list_changed(folder)
    drawings = {file: hash_text(file.with_suffix(".drawio")) for file in files}
    edited = [f"{file.stem}.drawio" for file, drawing in drawings.items()
              if drawing and drawing != record.get(file.stem, {}).get("drawing")]
    if edited:
        raise ExpectedError(f"Not made by the last conversion, or changed by hand since: {', '.join(edited)}. Ask the "
                            "user: rename them to keep the changes, or delete them to draw them again.")
    if not files:
        return "The drawings are up to date."
    try:
        output = convert(files)
    except ExpectedError:
        # The converter writes the good diagrams even when one of them is broken.
        remember(folder, [file for file in files if hash_text(file.with_suffix(".drawio")) != drawings[file]])
        raise
    remember(folder, files)
    return output
