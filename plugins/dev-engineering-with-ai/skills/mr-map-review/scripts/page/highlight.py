"""Syntax marks for the code on the page.

A whole version of a file is read, not the lines of a diff, so a comment or a string that starts above a hunk is
still known inside it. A mark is three numbers: where it starts in the line, its length, and its kind in KINDS.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

KINDS = ("comment", "string", "constant", "keyword", "type", "function", "key")
MAX_CHARACTERS = 500_000
# Longer lines mean minified code: nobody reads it, and the patterns slow down on it.
MAX_LINE_LENGTH = 3_000
HUNK = re.compile(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")

SLASH_COMMENT = r"//[^\n]*|/\*[\s\S]*?(?:\*/|\Z)"
BLOCK_COMMENT = r"/\*[\s\S]*?(?:\*/|\Z)"
HASH_COMMENT = r"(?<!\S)#[^\n]*"
QUOTED = r'"(?:[^"\\\n]|\\.)*"' + r"|'(?:[^'\\\n]|\\.)*'"
BACKQUOTED = r"`(?:[^`\\]|\\[\s\S])*`"
TRIPLE_QUOTED = r'"""(?:[^\\]|\\[\s\S])*?"""' + r"|'''(?:[^\\]|\\[\s\S])*?'''"
REGULAR_EXPRESSION = (r"(?:(?<=[=(,:\[!&|?{};])|(?<=[=(,:\[!&|?{};] ))"
                      r"/(?![/*\s])(?:[^/\\\n\[]|\\.|\[(?:[^\]\\\n]|\\.)*\])+/[a-z]*")
NUMBER = r"(?<![\w.])(?i:0[xob][\da-f_]+|\d[\d_]*(?:\.\d+)?(?:e[+-]?\d+)?[a-z%]*)"
WORD = r"[A-Za-z_$][\w$]*"
DECORATOR = r"@[A-Za-z_][\w.]*"
CONSTANTS = {"true", "false", "null", "undefined", "NaN", "None", "True", "False", "nil", "NULL", "nullptr"}
# These are ordinary names unless something of a declaration or an import follows.
CONTEXTUAL_KEYWORDS = {
    "type", "from", "of", "as", "get", "set", "match", "case", "namespace", "module", "record", "data",
}
AFTER_NAME = tuple(":,)=.;?([]")

C_WORDS = "break case continue default do else enum for goto if return switch while"
CLASS_WORDS = ("abstract catch class extends final finally implements import instanceof interface new package private "
               "protected public static super synchronized this throw throws try void")


@dataclass(frozen=True)
class Language:
    comment: str = ""
    string: str = ""
    constant: str = NUMBER
    keyword: str = ""
    type: str = ""
    function: str = ""
    key: str = ""
    word: str = WORD
    words: str = ""
    has_any_case: bool = False
    pattern: re.Pattern[str] = field(init=False)
    known_words: frozenset[str] = field(init=False)

    def __post_init__(self) -> None:
        order = ("comment", "key", "string", "keyword", "type", "function", "constant", "word")
        groups = [f"(?P<{name}>{getattr(self, name)})" for name in order if getattr(self, name)]
        object.__setattr__(self, "pattern", re.compile("|".join(groups), re.MULTILINE))
        words = self.words.lower() if self.has_any_case else self.words
        object.__setattr__(self, "known_words", frozenset(words.split()))


SCRIPT = Language(
    comment=SLASH_COMMENT, string=f"{QUOTED}|{BACKQUOTED}|{REGULAR_EXPRESSION}", function=DECORATOR,
    words="as async await break case catch class const continue debugger declare default delete do else enum export "
          "extends finally for from function get if implements import in instanceof interface keyof let namespace new "
          "of override private protected public readonly return satisfies set static super switch this throw try type "
          "typeof var void while yield")
PYTHON = Language(
    comment=r"#[^\n]*", string=f"(?i:\\b[rbuf]{{1,2}})?(?:{TRIPLE_QUOTED}|{QUOTED})", function=DECORATOR,
    words="and as assert async await break case class continue def del elif else except finally for from global if "
          "import in is lambda match nonlocal not or pass raise return self try while with yield")
GO = Language(
    comment=SLASH_COMMENT, string=f"{QUOTED}|`[^`]*`",
    words=f"{C_WORDS} chan const defer fallthrough func go import interface map package range select struct type var")
RUST = Language(
    comment=SLASH_COMMENT, string=r'"(?:[^"\\]|\\[\s\S])*"' + r"|'(?:[^'\\\n]|\\.)'", function=r"#!?\[[^\]\n]*\]|\w+!",
    words="as async await break const continue crate dyn else enum extern fn for if impl in let loop match mod move "
          "mut pub ref return self Self static struct super trait type unsafe use where while")
JAVA_LIKE = Language(
    comment=SLASH_COMMENT, string=f"{TRIPLE_QUOTED}|{QUOTED}", function=DECORATOR,
    words=f"{C_WORDS} {CLASS_WORDS} as async await base boolean byte char companion const data decimal double fun "
          "float foreach get in init int internal is lateinit let long namespace object open out override readonly "
          "record sealed set short string struct suspend using val var virtual when where yield")
C_LIKE = Language(
    comment=SLASH_COMMENT, string=QUOTED, function=r"^[ \t]*#[ \t]*\w+",
    words=f"{C_WORDS} auto bool catch char class const constexpr delete double explicit extern float friend inline int "
          "long namespace new noexcept operator override private protected public short signed sizeof static struct "
          "template this throw try typedef typename union unsigned using virtual void volatile")
SWIFT_LIKE = Language(
    comment=SLASH_COMMENT, string=f"{TRIPLE_QUOTED}|{QUOTED}", function=DECORATOR,
    words=f"{C_WORDS} {CLASS_WORDS} async await def deinit extension fileprivate func guard implicit in init inout "
          "internal is lazy let match mutating object override protocol required sealed self Self struct trait type "
          "val var weak where with yield")
PHP = Language(
    comment=f"{SLASH_COMMENT}|{HASH_COMMENT}", string=QUOTED,
    words=f"{C_WORDS} {CLASS_WORDS} array as echo elseif fn foreach function global include isset match namespace "
          "readonly require require_once trait unset use var yield")
RUBY = Language(
    comment=HASH_COMMENT, string=f"{QUOTED}|(?<!:):[a-z_]\\w*",
    words="alias and begin break case class def do else elsif end ensure for if in module next not or private public "
          "raise redo require rescue retry return self super then unless until when while yield")
SHELL = Language(
    comment=HASH_COMMENT, string=QUOTED, key=r"\$\{?[\w@#?*]+\}?",
    words="case do done elif else esac exit export fi for function if in local readonly return set shift then until "
          "while")
DOCKERFILE = Language(
    comment=HASH_COMMENT, string=QUOTED, key=r"\$\{?\w+\}?", word="",
    keyword=r"^[ \t]*(?i:FROM|RUN|CMD|LABEL|EXPOSE|ENV|ADD|COPY|ENTRYPOINT|VOLUME|USER|WORKDIR|ARG|ONBUILD|STOPSIGNAL"
            r"|HEALTHCHECK|SHELL)\b|\bAS\b")
SQL = Language(
    comment=rf"--[^\n]*|{BLOCK_COMMENT}", string=r"'(?:[^']|'')*'", has_any_case=True,
    words="add all alter and any as asc begin between by cascade case check column commit constraint create cross "
          "default delete desc distinct drop else end exists foreign from full function group having if in index inner "
          "insert into is join key left like limit not null offset on or order outer primary references returning "
          "right rollback select set table then transaction trigger union unique update using values view when where "
          "with")
CSS = Language(
    comment=BLOCK_COMMENT, string=QUOTED, constant=rf"#[0-9a-fA-F]{{3,8}}\b|{NUMBER}", word="",
    key=r"(?<![\w-])[\w-]+(?=[ \t]*:[^:{\n]*[;\n])", keyword=r"@[\w-]+|!important\b",
    type=r"(?!#[0-9a-fA-F]{3,8}\b)[.#][A-Za-z_][\w-]*",
    function=r"[\w-]+(?=\()")
SCSS = Language(
    comment=SLASH_COMMENT, string=CSS.string, constant=CSS.constant, word="", key=CSS.key, keyword=CSS.keyword,
    type=CSS.type, function=CSS.function)
MARKUP = Language(
    comment=r"<!--[\s\S]*?(?:-->|\Z)", string=r"""(?<==)(?:"[^"]*"|'[^']*')""", keyword=r"</?[A-Za-z][\w:.-]*|/?>",
    key=r"(?<=\s)[\w:@.-]+(?==)", constant="", word="")
JSON = Language(comment=SLASH_COMMENT, key=r'"(?:[^"\\\n]|\\.)*"(?=\s*:)', string=QUOTED)
YAML = Language(
    comment=HASH_COMMENT, string=QUOTED, key=r"""(?<![^\s{,\[])[\w./$"'-]+(?=:(?:\s|$))""",
    word=r"(?<=: )(?:true|false|null|yes|no|on|off)(?=\s|$)", words="true false null yes no on off")
TOML = Language(
    comment=r"(?<!\S)[#;][^\n]*", string=f"{TRIPLE_QUOTED}|{QUOTED}", key=r"""^[ \t]*[\w."'-]+(?=[ \t]*=)""",
    type=r"^[ \t]*\[[^\n]*\](?=[ \t]*(?:#|$))")
TERRAFORM = Language(
    comment=f"{HASH_COMMENT}|{SLASH_COMMENT}", string=QUOTED, key=r"^[ \t]*[\w-]+(?=[ \t]*=)",
    words="data dynamic for if in locals module moved output provider resource terraform variable")
MARKDOWN = Language(
    comment=r"<!--[\s\S]*?(?:-->|\Z)", string=r"^[ \t]*```[\s\S]*?(?:^[ \t]*```|\Z)|`[^`\n]+`", constant="", word="",
    keyword=r"^#{1,6} [^\n]*", type=r"\*\*[^*\n]+\*\*", function=r"\[[^\]\n]*\]\([^)\n]*\)")

LANGUAGES_BY_EXTENSION = {
    extension: language for extensions, language in (
        ("js jsx mjs cjs ts tsx mts cts vue svelte", SCRIPT), ("py pyi", PYTHON), ("go", GO), ("rs", RUST),
        ("java kt kts cs groovy gradle", JAVA_LIKE), ("c h cc cpp cxx hpp m proto", C_LIKE),
        ("swift scala dart", SWIFT_LIKE), ("php", PHP), ("rb rake", RUBY), ("sh bash zsh mk", SHELL), ("sql", SQL),
        ("css", CSS), ("scss less sass", SCSS),
        ("html htm xml svg xhtml", MARKUP), ("json jsonc json5", JSON), ("yml yaml", YAML), ("toml ini cfg conf", TOML),
        ("tf tfvars hcl", TERRAFORM), ("md mdx markdown", MARKDOWN),
    ) for extension in extensions.split()}


def find_language(path: str) -> Language | None:
    name = path.rsplit("/", 1)[-1].lower()
    if name.startswith("dockerfile") or name.endswith(".dockerfile"):
        return DOCKERFILE
    if name in ("makefile", "jenkinsfile", "gemfile"):
        return {"makefile": SHELL, "jenkinsfile": JAVA_LIKE, "gemfile": RUBY}[name]
    return LANGUAGES_BY_EXTENSION.get(name.rsplit(".", 1)[-1]) if "." in name else None


def classify_word(word: str, text: str, start: int, end: int, language: Language) -> str | None:
    following = text[end:end + 40].lstrip(" \t")
    is_member = text[start - 1:start] == "." and text[max(0, start - 3):start] != "..."
    known_word = word.lower() if language.has_any_case else word
    if not is_member:
        if word in CONSTANTS:
            return "constant"
        is_plain_name = word in CONTEXTUAL_KEYWORDS and following.startswith(AFTER_NAME)
        if known_word in language.known_words and not is_plain_name:
            return "keyword"
    if following.startswith("("):
        return "function"
    if word[0].isupper():
        return "constant" if len(word) > 1 and word.isupper() else "type"
    return None


def list_marks(text: str, path: str) -> list[list[int]]:
    """Marks for every line of the text, empty where the language is unknown or the code is minified."""
    lines = text.split("\n")
    marks: list[list[int]] = [[] for _ in lines]
    language = find_language(path)
    is_too_large = len(text) > MAX_CHARACTERS or max(map(len, lines)) > MAX_LINE_LENGTH
    if language is None or is_too_large:
        return marks
    number, line_start = 0, 0
    for match in language.pattern.finditer(text):
        kind = match.lastgroup
        if kind == "word":
            kind = classify_word(match[0], text, match.start(), match.end(), language)
        if kind is None:
            continue
        while line_start + len(lines[number]) < match.start():
            line_start += len(lines[number]) + 1
            number += 1
        first_line_start, line = line_start, number
        for piece in match[0].split("\n"):
            start = max(match.start(), first_line_start) - first_line_start
            blank = len(piece) - len(piece.lstrip())
            if piece.strip():
                marks[line] += [start + blank, len(piece.strip()), KINDS.index(kind)]
            first_line_start += len(lines[line]) + 1
            line += 1
    return marks


def clip_marks(marks: list[int], length: int) -> list[int]:
    clipped = []
    for start, size, kind in zip(*[iter(marks)] * 3, strict=True):
        if start < length:
            clipped += [start, min(size, length - start), kind]
    return clipped


def list_diff_marks(diff: str, old_marks: list[list[int]], new_marks: list[list[int]]) -> list[list[int]]:
    """Marks for every line of a diff, counted from the character after the sign."""
    marks = []
    old_line = new_line = 0
    for line in diff.split("\n"):
        hunk = HUNK.match(line)
        if hunk:
            old_line, new_line = int(hunk[1]) - 1, int(hunk[2]) - 1
        if hunk or line[:1] not in ("+", "-", " "):
            marks.append([])
            continue
        source, number = (old_marks, old_line) if line[0] == "-" else (new_marks, new_line)
        marks.append(clip_marks(source[number], len(line) - 1) if number < len(source) else [])
        old_line += line[0] != "+"
        new_line += line[0] != "-"
    return marks
