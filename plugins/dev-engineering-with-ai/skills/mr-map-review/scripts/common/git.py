"""Read-only questions to git and the error that is shown without a traceback."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path


# Settings of the user that would change what the scripts read.
GIT_SETTINGS = ("-c", "log.showSignature=false", "-c", "i18n.logOutputEncoding=UTF-8",
                "-c", "diff.suppressBlankEmpty=false")
SECRET_FILE = re.compile(
    r"\.env(?:rc|[._-].+)?"
    r"|.+\.env(?:[._-](?:local|dev|development|test|testing|stage|staging|prod|production|ci|docker|bak|backup|old))?")
EXAMPLE_FILE = re.compile(r".+[._-](?:example|sample|template|dist)")


class ExpectedError(Exception):
    pass


def run_git(repository: Path | str, *arguments: str) -> str:
    command = ["git", "-C", str(repository), *GIT_SETTINGS, "--literal-pathspecs", *arguments]
    # Decoded by hand: text mode would turn \r\n into \n and shift the lines of a diff.
    return subprocess.run(command, check=True, capture_output=True).stdout.decode("utf-8", "replace")


def find_repository_root(folder: Path) -> Path:
    try:
        return Path(run_git(folder, "rev-parse", "--show-toplevel").removesuffix("\n"))
    except FileNotFoundError:
        raise ExpectedError("git is not installed.") from None
    except subprocess.CalledProcessError:
        raise ExpectedError("This folder is not a git repository. Run the skill from the project's folder.") from None


def has_commit(repository: Path | str, sha: str) -> bool:
    try:
        run_git(repository, "cat-file", "-e", f"{sha}^{{commit}}")
    except subprocess.CalledProcessError:
        return False
    return True


def has_file_at(repository: Path | str, sha: str, path: str) -> bool:
    try:
        return run_git(repository, "cat-file", "-t", f"{sha}:{path}").strip() == "blob"
    except subprocess.CalledProcessError:
        return False


def read_file_at(repository: Path | str, sha: str, path: str) -> str:
    return run_git(repository, "show", f"{sha}:{path}")


def count_lines(text: str) -> int:
    return text.count("\n") + (1 if text and not text.endswith("\n") else 0)


def is_secret_file(path: str) -> bool:
    name = path.rsplit("/", 1)[-1].lower()
    return bool(SECRET_FILE.fullmatch(name)) and not EXAMPLE_FILE.fullmatch(name)


def is_unreadable_name(path: str | None) -> bool:
    """The name is not in UTF-8. Its lost bytes were replaced, so git cannot find the file by it."""
    return "\ufffd" in (path or "")
