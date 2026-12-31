"""The charts of the report of the assess-repo skill, and the table of grades."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from typing import Any

import assess.charts
import pytest
from assess_repo_helpers import SKILL, finding, graded, planned, run

WORDS = {**assess.charts.WORDS, "stays": "Ohne <Änderung>", "code_total": "Summe: {count}", "decimal_mark": ","}


@pytest.fixture
def out(project: Path, tmp_path: Path) -> Path:
    folder = planned(project, tmp_path, [finding()])
    graded(folder, "confirmed")
    return folder


def texts(path: Path) -> list[str]:
    return [item.text or "" for item in ElementTree.parse(path).iter("{http://www.w3.org/2000/svg}text")]


def errors(out: Path, report: str) -> dict[str, Any]:
    (out / "report.md").write_text(report)
    found = run("assessment", "check-report", "--out", out)[1]
    return {name: found[name] for name in ("charts_absent_or_old", "grades_that_differ_in_section_5")}


def test_the_charts_show_what_was_counted(out: Path) -> None:
    _, answer = run("assessment", "charts", "--out", out)
    assert answer["put_into_the_report"] == [
        "![Lines of code to change](charts/code.svg)",
        "![Problems by severity](charts/problems.svg)",
    ]
    code = json.loads((out / "assessment.json").read_text())["scope_of_work"]["code_to_change"]["without_tests"]
    shown = " ".join(texts(out / "charts" / "code.svg"))
    assert all(f"{row['lines']} ({row['percent']}%)" in shown for row in code["rows"].values())
    assert "1 (100%)" in texts(out / "charts" / "problems.svg") and "0 (0%)" in texts(out / "charts" / "problems.svg")


def test_the_words_are_in_the_language_of_the_report(out: Path) -> None:
    (out / "chart-words.json").write_text(json.dumps(WORDS))
    run("assessment", "charts", "--out", out)
    shown = texts(out / "charts" / "code.svg")
    assert "Ohne <Änderung>" in shown and shown[-1].startswith("Summe: ")
    assert "," in " ".join(shown) and "." not in " ".join(shown)


@pytest.mark.parametrize("words", [None, {"stays": "x"}, {**WORDS, "code_total": "Summe"}])
def test_words_that_are_absent_or_incomplete_stop_the_drawing(words: Any, out: Path) -> None:
    plan = json.loads((out / "plan.json").read_text())
    (out / "plan.json").write_text(json.dumps({**plan, "language": "German"}))
    if words:
        (out / "chart-words.json").write_text(json.dumps(words))
    with pytest.raises(AssertionError, match="chart-words.json"):
        run("assessment", "charts", "--out", out)


def test_a_bar_is_as_long_as_its_share_and_a_tiny_one_is_visible() -> None:
    rows = [("a", 0.5, "1", "#111111"), ("b", 0.0001, "1", "#222222"), ("c", 0.0, "0", "#333333")]
    drawing = ElementTree.fromstring(assess.charts.picture("t", rows, "f"))
    bars = {item.get("fill"): float(item.get("width") or 0) for item in drawing if item.tag.endswith("rect")}
    assert (bars["#111111"], bars["#222222"], "#333333" in bars) == (assess.charts.BAR / 2, 3, False)


def test_a_chart_that_is_old_or_not_shown_is_named(out: Path) -> None:
    shown = "![a](charts/code.svg) ![b](charts/problems.svg)\n"
    assert len(errors(out, shown)["charts_absent_or_old"]) == 2
    run("assessment", "charts", "--out", out)
    assert errors(out, shown)["charts_absent_or_old"] == []
    assert errors(out, "![a](charts/code.svg)")["charts_absent_or_old"] == ["problems.svg: the report does not show it"]
    (out / "charts" / "code.svg").write_text("<svg/>")
    assert errors(out, shown)["charts_absent_or_old"] == ["code.svg: draw the charts again"]


def test_the_marks_of_section_five_are_counted(out: Path) -> None:
    parts = json.loads((out / "assessment.json").read_text())["components"]
    marks = [assess.charts.GRADE_MARKS.get(level["result"]) for part in parts for level in part["levels"].values()]
    row = "".join(f"| {mark} " for mark in marks if mark) + "|"
    legend = "🟢 Strong · 🔴 Missing"
    differ = lambda text: errors(out, text)["grades_that_differ_in_section_5"]
    assert differ(f"## 5. Grades\n\n{legend}\n\n{row}\n\n## 6. Rest\n") == []
    assert differ(f"## 5. Grades\n\n{row}| 🔴 |\n") == ["🔴 1 instead of 0"]
    assert differ(f"## 4. Problems\n\n{row}\n") != []


def test_the_skill_draws_before_it_writes() -> None:
    step = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("### 9. Report")[1]
    assert step.index("assessment.py\" charts") < step.index("report.md` by the template") < step.index("check-report")
