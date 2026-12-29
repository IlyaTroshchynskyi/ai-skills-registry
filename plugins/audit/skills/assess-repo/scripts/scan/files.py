"""Walk a repository and read its files, without following links or entering a second copy of the code."""

from __future__ import annotations

import os
from pathlib import Path

from common.results import RESULTS_FOLDER

from scan.patterns import OFTEN_SOURCE, READ_LIMIT, SKIPPED_FOLDERS


def is_skipped(folder: str) -> bool:
    return folder in SKIPPED_FOLDERS or folder.startswith(RESULTS_FOLDER)


def walk(repo: Path, out: Path, committed: set[str]) -> tuple[list[Path], list[str]]:
    """List the files. `committed` holds the folders of the last commit."""
    found: list[Path] = []
    skipped: list[str] = []
    for current, folders, names in os.walk(repo, followlinks=False):
        here = Path(current)
        leave = {
            name
            for name in folders
            if (
                is_skipped(name)
                and not (name in OFTEN_SOURCE and (here / name).relative_to(repo).as_posix() in committed)
            )
            or (here / name).resolve() == out
            or (here / name / "pyvenv.cfg").is_file()
            or is_other_checkout(here / name)
        }
        skipped += [(here / name).relative_to(repo).as_posix() + "/" for name in sorted(leave)]
        folders[:] = sorted(set(folders) - leave)
        found += [here / name for name in sorted(names) if not (here / name).is_symlink()]
    return found, skipped


def read_text(path: Path) -> str | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if len(data) > READ_LIMIT or b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


def is_other_checkout(folder: Path) -> bool:
    """Another clone or a worktree inside the repository is a second copy of code. A submodule is not."""
    mark = folder / ".git"
    return mark.is_dir() or (mark.is_file() and "/worktrees/" in (read_text(mark) or ""))
