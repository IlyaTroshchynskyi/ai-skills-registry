"""Which numbers in the texts are tasks, which files hold secrets and what a link asks for. No git, no GitLab."""
import sys
import time

import pytest
from helpers import PROJECT_URL, SKILL_DIR

sys.path.insert(0, str(SKILL_DIR / "scripts"))

from change.gitlab import list_task_references  # noqa: E402
from change.target import parse_target  # noqa: E402
from common.git import is_secret_file  # noqa: E402

LONG_URL = "https://gitlab.example.com/company/platform/backend/orders-service"


def name_tasks(description: str, title: str = "", messages: str = "", url: str = PROJECT_URL) -> dict[str, bool]:
    return {reference["name"]: reference["is_task"]
            for reference in list_task_references(title, description, messages, url)}


@pytest.mark.parametrize(("description", "expected"), [
    ("<!-- Example: Closes #123 -->\nText", {}),
    ("<!-- never closed: Closes #123", {}),
    ("```css\ncolor: #333;\n```\nCloses #5", {"#5": True}),
    ("> ```css\n> color: #333;\n> ```\n\nCloses #5", {"#5": True}),
    ("- list\n\n  ~~~\n  a: #333\n  ~~~\n  Closes #5", {"#5": True}),
    ("````md\n```\n#333\n```\n````\nCloses #5", {"#5": True}),
    ("```js one line```\nCloses #5", {"#5": True}),
    ("Text with `<!--` and `#333`.\n\nCloses #5", {"#5": True}),
])
def test_numbers_outside_the_prose_name_no_task(description: str, expected: dict[str, bool]) -> None:
    assert name_tasks(description) == expected


@pytest.mark.parametrize(("description", "expected"), [
    (f"Closes {PROJECT_URL}/-/issues/5, {PROJECT_URL}/-/issues/6", {"#5": True, "#6": True}),
    (f"Closes {PROJECT_URL}/-/issues/5#note_12, {PROJECT_URL}/-/issues/6", {"#5": True, "#6": True}),
    ("Closes [#5](x) and relates to #7", {"#5": True, "#7": True}),
    (f"Closes [#5]({PROJECT_URL}/-/issues/5), [#6]({PROJECT_URL}/-/issues/6)", {"#5": True, "#6": True}),
    ("Closes #5/#6/#7", {"#5": True, "#6": True, "#7": True}),
    ("Closes #5, other/project#6\nand #7", {"#5": True, "other/project#6": True, "#7": True}),
    ("Closes #5. Same idea as #6, #7", {"#5": True, "#6": False, "#7": False}),
    ("Closes #5 (see #6)", {"#5": True, "#6": False}),
    ("The prefix #5 is not a keyword. Closes #6", {"#6": True, "#5": False}),
])
def test_every_task_of_a_list_is_a_task(description: str, expected: dict[str, bool]) -> None:
    assert name_tasks(description) == expected


def test_long_links_do_not_push_the_keyword_out_of_sight() -> None:
    links = ", ".join(f"{LONG_URL}/-/issues/{number}" for number in range(1, 7))

    assert name_tasks(f"Closes {links}", url=LONG_URL) == {f"#{number}": True for number in range(1, 7)}


@pytest.mark.parametrize(("description", "messages", "expected"), [
    ("No number", "Title\n\nCloses #12", {"#12": True}),
    ("Same idea as #99", "Title\n\nCloses #12", {"#12": True, "#99": False}),
    ("Same idea as #99", "Title mentions #12", {"#99": True}),
    ("", "Title mentions #12", {"#12": True}),
    ("Closes #5", "Closes #12", {"#5": True}),
])
def test_commits_name_the_task_when_the_description_does_not(description: str, messages: str, expected: dict) -> None:
    assert name_tasks(description, messages=messages) == expected


@pytest.mark.parametrize("text", [
    "Closes " + "/".join(f"#{number}" for number in range(1200, 1260)) + " (see #7)",
    "Closes " + ", ".join(f"[#{number}](x)" for number in range(3000)) + " (see #7)",
    "Closes " + "a/-.#1" * 20_000, "http://" * 20_000, "Closes #1" + "](," + "," * 50_000 + "x #2",
    "`" + " ``" * 20_000, "<!--" * 20_000, "```\n" * 20_001, "Closes" + " " * 50_000 + "#1", "a/" * 50_000,
])
def test_strange_descriptions_do_not_hang(text: str) -> None:
    started = time.monotonic()
    name_tasks(text)

    assert time.monotonic() - started < 3


@pytest.mark.parametrize("path", [
    ".env", ".envrc", ".env.local", "config/prod.env", "docker.env", "PROD.ENV", ".env-prod", ".env_local",
    "prod.env.local", "example.env",
])
def test_files_with_settings_are_secret(path: str) -> None:
    assert is_secret_file(path)


@pytest.mark.parametrize("path", [
    ".env.example", ".env-example", ".env.local.sample", "prod.env.template", "src/env.ts", "src/vite.env.d.ts",
    "environment.py", ".environment", "env",
])
def test_examples_and_code_are_not_secret(path: str) -> None:
    assert not is_secret_file(path)


@pytest.mark.parametrize(("tail", "expected"), [
    ("merge_requests/7/diffs?commit_id=0123456789ABCDEF", {"iid": 7, "sha": "0123456789abcdef"}),
    ("merge_requests/7/diffs?view=inline&commit_id=0123456#note_1", {"iid": 7, "sha": "0123456"}),
    ("merge_requests/7/diffs?commit_id=", {"iid": 7}),
    ("merge_requests/7/diffs?view=inline", {"iid": 7}),
    ("commit/0123456", {"sha": "0123456"}),
])
def test_link_to_one_commit_of_a_merge_request_asks_for_the_commit(tail: str, expected: dict) -> None:
    assert parse_target(f"{PROJECT_URL}/-/{tail}", PROJECT_URL) == expected
