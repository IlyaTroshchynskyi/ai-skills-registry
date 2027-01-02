"""What the texts of system-design promise each other: steps, questions, files, commands."""
import json
import re
import sys

from helpers import ROOT
from test_package import DESCRIPTION_LIMIT, read, split_frontmatter

SKILL_DIR = ROOT / "skills" / "system-design"
sys.path.insert(0, str(SKILL_DIR / "scripts"))

from model.checks import DECISION_HEADINGS  # noqa: E402

QUESTIONS = ROOT / "references" / "system-design" / "questions.md"


def test_only_the_user_starts_the_skill() -> None:
    front, body = split_frontmatter(SKILL_DIR / "SKILL.md")

    description = re.search(r"^description: (.+)$", front, re.MULTILINE).group(1)

    assert re.search(r"^name: system-design$", front, re.MULTILINE)
    assert re.search(r"^disable-model-invocation: true$", front, re.MULTILINE)
    assert len(description) <= DESCRIPTION_LIMIT and "Not for judging an existing system" in description
    assert "$ARGUMENTS" in body and len(body.splitlines()) < 250


def test_every_file_the_texts_name_exists() -> None:
    text = read(SKILL_DIR / "SKILL.md")

    own = set(re.findall(r"\$\{CLAUDE_SKILL_DIR\}/([\w./-]+)", text))
    shared = set(re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+)", text))

    assert {"scripts/design.py", "scripts/prices.py", "references/output.md", "references/reviewer.md"} <= own
    assert all((SKILL_DIR / path).is_file() for path in own) and shared
    assert all((ROOT / path).is_file() for path in shared)


def test_running_the_code_of_another_plugin_needs_a_yes() -> None:
    front, body = split_frontmatter(SKILL_DIR / "SKILL.md")

    commands = set(re.findall(r"^python3 -I \$\{CLAUDE_SKILL_DIR\}/scripts/design\.py (\w+)", body, re.MULTILINE))
    allowed = set(re.findall(r"scripts/design\.py (\w+) \*\)", front))

    assert commands == {"new", "show", "build", "check", "drawio"}
    assert allowed == commands - {"drawio"}


def test_twelve_of_thirty_questions_go_to_the_user() -> None:
    headings = re.findall(r"^### (\d+)\. .+ — (ask, (\d+) of 12|derive|propose)$", read(QUESTIONS), re.MULTILINE)

    assert [int(number) for number, _, _ in headings] == list(range(1, 31))
    assert [int(place) for _, _, place in headings if place] == list(range(1, 13))


def test_steps_show_the_eighteen_derived_questions() -> None:
    derived = {int(number) for number, kind in
               re.findall(r"^### (\d+)\. .+ — (derive|propose)$", read(QUESTIONS), re.MULTILINE)}
    blocks = re.findall(r"^\d\. \*\*\w+\*\* \((?:questions )?([\d–, ]+)\)", read(SKILL_DIR / "SKILL.md"), re.MULTILINE)

    shown = set()
    for block in blocks:
        for span in block.split(", "):
            first, _, last = span.partition("–")
            shown |= set(range(int(first), int(last or first) + 1))

    assert len(blocks) == 4 and shown == derived and len(derived) == 18


def test_format_reference_has_examples_that_parse() -> None:
    examples = re.findall(r"```json\n(.*?)```", read(SKILL_DIR / "references" / "design-format.md"), re.DOTALL)

    parsed = [json.loads(example if example.startswith("{") else f"{{{example}}}") for example in examples]

    assert len(parsed) == 4 and "deployment" in parsed[-1]["system"]


def test_decisions_look_like_those_of_docs_keeper() -> None:
    ours = read(SKILL_DIR / "references" / "output.md").split("## docs/decisions/")[1]
    theirs = read(ROOT.parent / "docs-keeper" / "references" / "docs-template.md").split("# NNNN. ")[1]

    headings = [re.findall(r"^## .+$", text.split("```")[position], re.MULTILINE)
                for text, position in ((ours, 1), (theirs, 0))]

    assert headings[0] == headings[1] == list(DECISION_HEADINGS)


def test_interrupted_work_is_looked_for_before_anything_is_asked() -> None:
    start = read(SKILL_DIR / "SKILL.md").split("### 1. Start")[1].split("### 2.")[0]

    places = [start.index(text) for text in ("design.json` is there", "architecture.md` is there",
                                             "ask what they want to build", "design.py new")]

    assert places == sorted(places)


def test_one_reviewer_is_enough() -> None:
    assert "fresh reviewer" not in read(SKILL_DIR / "references" / "reviewer.md")


def test_code_of_the_drawio_plugin_is_not_copied() -> None:
    assert not list(SKILL_DIR.rglob("*.js"))
