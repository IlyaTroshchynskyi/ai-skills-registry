"""Which words of the code get which colour."""
import sys
import time

import pytest
from helpers import SKILL_DIR

sys.path.insert(0, str(SKILL_DIR / "scripts"))

from page.highlight import KINDS, MAX_CHARACTERS, MAX_LINE_LENGTH, list_diff_marks, list_marks  # noqa: E402


def name_marks(lines: list[str], marks: list[list[int]]) -> list[list[tuple[str, str]]]:
    return [[(line[start:start + size], KINDS[kind]) for start, size, kind in zip(*[iter(found)] * 3, strict=True)]
            for line, found in zip(lines, marks, strict=True)]


def mark_diff(path: str, old: str, new: str, diff: str) -> list[list[tuple[str, str]]]:
    marks = list_diff_marks(diff, list_marks(old, path), list_marks(new, path))
    return name_marks([line[1:] for line in diff.split("\n")], marks)


@pytest.mark.parametrize(("path", "text", "expected"), [
    ("a.ts", r"const id = read(MAX_SIZE, 'it\'s'); // go", [
        ("const", "keyword"), ("read", "function"), ("MAX_SIZE", "constant"), (r"'it\'s'", "string"),
        ("// go", "comment")]),
    ("a.tsx", "from: string, a.type, a.delete(b)", [("delete", "function")]),
    ("a.js", "x = /['\"`]/g; y = a / 2 / b", [("/['\"`]/g", "string"), ("2", "constant")]),
    ("a.py", "@cached\nasync def go(x: Order = None): pass  # it's", [
        ("@cached", "function"), ("async", "keyword"), ("def", "keyword"), ("go", "function"), ("Order", "type"),
        ("None", "constant"), ("pass", "keyword"), ("# it's", "comment")]),
    ("a.py", 'x = """one\n  two"""', [('"""one', "string"), ('two"""', "string")]),
    ("a.yml", "- name: true # c\n  url: http://x/#a", [
        ("name", "key"), ("true", "constant"), ("# c", "comment"), ("url", "key")]),
    ("a.json", '{"a": "b", "n": 1}', [('"a"', "key"), ('"b"', "string"), ('"n"', "key"), ("1", "constant")]),
    ("a.sql", "select 'it''s' FROM t -- x", [
        ("select", "keyword"), ("'it''s'", "string"), ("FROM", "keyword"), ("-- x", "comment")]),
    ("a.css", ".a { color: #fff; }", [(".a", "type"), ("color", "key"), ("#fff", "constant")]),
    ("Dockerfile", "FROM node AS build", [("FROM", "keyword"), ("AS", "keyword")]),
    ("a.unknown", "const a = 1", []),
    ("LICENSE", "for if while", []),
    ("a.js", "const a = 1;\n" * (MAX_CHARACTERS // 10), []),
    ("a.min.js", "const a = 1;" * (MAX_LINE_LENGTH // 10), []),
])
def test_words_get_their_kind(path: str, text: str, expected: list[tuple[str, str]]) -> None:
    named = name_marks(text.split("\n"), list_marks(text, path))

    assert [mark for line in named for mark in line] == expected


def test_diff_that_starts_inside_a_comment_knows_it() -> None:
    old = "/*\nconst note\nold words */\nrun();\n"
    new = "/*\nconst note\nnew words */\nrun();\n"
    diff = "@@ -2,3 +2,3 @@\n const note\n-old words */\n+new words */\n run();\n\\ No newline at end of file"

    marks = mark_diff("a.ts", old, new, diff)

    assert marks == [[], [("const note", "comment")], [("old words */", "comment")], [("new words */", "comment")],
                     [("run", "function")], []]


def test_removed_quote_does_not_colour_the_new_side() -> None:
    diff = "@@ -1,3 +1,2 @@\n-a = `open\n-still`\n+a = 1\n const b"

    marks = mark_diff("a.js", "a = `open\nstill`\nconst b", "a = 1\nconst b", diff)

    assert marks[1:] == [[("`open", "string")], [("still`", "string")], [("1", "constant")], [("const", "keyword")]]


@pytest.mark.parametrize("path", ["a.ts", "a.py", "a.css", "a.md", "a.html", "a.yml", "a.toml", "a.sql", "a.sh"])
def test_strange_text_does_not_hang_the_build(path: str) -> None:
    line = MAX_LINE_LENGTH - 1
    texts = ["[" * line, "a" * line, "'" * line, "`" + "a\n" * 100_000, '"""' + '"" \n' * 50_000,
             "/*" + "x\n" * 100_000, "<!-- \n" * 50_000, ("  " * 100 + "\n") * 1_000]

    started = time.monotonic()
    for text in texts:
        list_marks(text, path)

    assert time.monotonic() - started < 5


def test_marks_stop_where_a_long_line_is_cut() -> None:
    text = f"const a = '{'x' * 50}';"

    marks = mark_diff("a.js", "", text, f"@@ -0,0 +1 @@\n+{text[:20]}")

    assert marks[1] == [("const", "keyword"), ("'xxxxxxxxx", "string")]
