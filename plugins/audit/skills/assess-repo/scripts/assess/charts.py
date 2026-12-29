"""Draw the charts of the report as SVG files, and compare the report with what was counted."""

from __future__ import annotations

import re
from collections import Counter
from html import escape
from pathlib import Path

from common.results import read_json

from assess.constants import HOLDS, LEVELS, NO_DATA, NOT_FOUND, SEVERITIES, Json

FOLDER = "charts"
WORDS_FILE = "chart-words.json"
WORDS = {
    "code_title": "Lines of code to change",
    "rewrite": "Replaced",
    "before_new_features": "Before new features",
    "can_wait": "Can wait",
    "stays": "No change",
    "code_total": "Total: {count} lines of code without tests",
    "problems_title": "Problems by severity",
    "problems_total": "Total: {count} problems, without bugs",
    "decimal_mark": ".",
}
RED, ORANGE, AMBER, BLUE, GREEN, DARK = "#ec1b47", "#c4620a", "#e3a33a", "#00a6eb", "#12995a", "#7a1f3d"
CODE_COLORS = {"rewrite": DARK, "before_new_features": RED, "can_wait": AMBER, "stays": GREEN}
SEVERITY_COLORS = dict(zip(SEVERITIES, (RED, ORANGE, AMBER, BLUE)))
# A picture inside the text of a Markdown file is often removed, but a coloured sign in a table stays.
GRADE_MARKS = {
    LEVELS["S"]: "🟢",
    LEVELS["A"]: "🔵",
    LEVELS["N"]: "🟡",
    LEVELS["M"]: "🔴",
    NO_DATA: "⚪",
    NOT_FOUND: "⚪",
}
TRACK, WIDTH, BAR, LETTER = "#e6e9ee", 590, 300, 7.2

Row = tuple[str, float, str, str]


def words_of(out: Path) -> dict[str, str]:
    """Return the words of the charts in the language of the report."""
    path = out / WORDS_FILE
    if not path.is_file():
        language = str(read_json(out / "plan.json").get("language") or "English")
        if language.lower() != "english":
            raise SystemExit(f"write the words of the charts in {language} to {path}: {', '.join(WORDS)}")
        return WORDS
    words = read_json(path)
    if not isinstance(words, dict) or words.keys() != WORDS.keys() or not all(words.values()):
        raise SystemExit(f"{WORDS_FILE} needs exactly these words: {', '.join(WORDS)}")
    if not all("{count}" in str(words[name]) for name in ("code_total", "problems_total")):
        raise SystemExit(f"{WORDS_FILE}: code_total and problems_total need {{count}}")
    return {name: str(word) for name, word in words.items()}


def grouped(number: int) -> str:
    return f"{number:,}".replace(",", "\u00a0")


def picture(title: str, rows: list[Row], footer: str) -> str:
    """Draw one chart: a name, a bar on a grey track and the number with its share in each row."""
    start = max(130, round(15 + LETTER * max(len(name) for name, *_ in rows) + 12))
    numbers = start + BAR + 12
    needed = (numbers + round(LETTER * max(len(text) for _, _, text, _ in rows)), round(LETTER * len(footer)))
    width = max(WIDTH, *(one + 20 for one in needed))
    height = 38 + 26 * len(rows) + 34
    font = 'font-family="Arial, sans-serif"'
    text = lambda x, y, words, more: f'  <text x="{x}" y="{y}" {font} {more}>{escape(words)}</text>'
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}"'
        f' role="img" aria-label="{escape(title)}">',
        f'  <rect width="{width}" height="{height}" fill="#ffffff" rx="6"/>',
        text(15, 22, title, 'font-size="13" font-weight="bold" fill="#333333"'),
    ]
    for number, (name, share, value, color) in enumerate(rows):
        top = 36 + 26 * number
        lines.append(text(15, top + 13, name, 'font-size="12" fill="#333333"'))
        lines.append(f'  <rect x="{start}" y="{top}" width="{BAR}" height="16" fill="{TRACK}" rx="3"/>')
        if share:
            # A share of a tenth of a percent would be invisible.
            filled = max(3.0, round(BAR * share, 1))
            size = f'width="{filled}" height="16" fill="{color}" rx="{min(3, filled / 2)}"'
            lines.append(f'  <rect x="{start}" y="{top}" {size}/>')
        lines.append(text(numbers, top + 13, value, 'font-size="12" font-weight="bold" fill="#333333"'))
    lines.append(text(width // 2, height - 13, footer, 'font-size="11" fill="#777777" text-anchor="middle"'))
    return "\n".join([*lines, "</svg>"]) + "\n"


def drawn(out: Path) -> dict[str, tuple[str, str]]:
    """Return the title and the picture of each chart that this assessment has."""
    result, words = read_json(out / "assessment.json"), words_of(out)
    charts = {}
    code = result["scope_of_work"]["code_to_change"]["without_tests"]
    if code:
        rows = [
            (
                words[name],
                row["lines"] / code["lines"],
                f"{grouped(row['lines'])} ({row['percent'].replace('.', words['decimal_mark'])}%)",
                CODE_COLORS[name],
            )
            for name, row in code["rows"].items()
        ]
        footer = words["code_total"].replace("{count}", grouped(code["lines"]))
        charts["code.svg"] = (words["code_title"], picture(words["code_title"], rows, footer))
    counts = Counter(finding["severity"] for finding in result["findings"] if finding["status"] in HOLDS)
    total = sum(counts.values())
    if total:
        rows = [
            (name, counts[name] / total, f"{counts[name]} ({100 * counts[name] / total:.0f}%)", SEVERITY_COLORS[name])
            for name in SEVERITIES
        ]
        footer = words["problems_total"].replace("{count}", str(total))
        charts["problems.svg"] = (words["problems_title"], picture(words["problems_title"], rows, footer))
    return charts


def draw_charts(out: Path) -> Json:
    """Write the charts, and return the lines that show them in the report."""
    charts, folder = drawn(out), out / FOLDER
    folder.mkdir(exist_ok=True)
    for old in folder.glob("*.svg"):
        old.unlink()
    for name, (_, text) in charts.items():
        (folder / name).write_text(text, encoding="utf-8")
    return {"put_into_the_report": [f"![{title}]({FOLDER}/{name})" for name, (title, _) in charts.items()]}


def chart_errors(out: Path, report: str, components: list[Json]) -> Json:
    """Name the charts that are absent, old or not shown, and the grades that the table of section 5 has wrong."""
    wrong = []
    for name, (_, text) in drawn(out).items():
        path = out / FOLDER / name
        if not path.is_file() or path.read_text(encoding="utf-8") != text:
            wrong.append(f"{name}: draw the charts again")
        elif f"]({FOLDER}/{name})" not in report:
            wrong.append(f"{name}: the report does not show it")
    section = re.search(r"^## 5\b.*?(?=^## \d|\Z)", report, flags=re.MULTILINE | re.DOTALL)
    table = "".join(line for line in (section.group(0) if section else "").splitlines() if line.startswith("|"))
    grades = Counter(GRADE_MARKS.get(item["result"]) for part in components for item in part["levels"].values())
    differ = [
        f"{mark} {table.count(mark)} instead of {grades[mark]}"
        for mark in dict.fromkeys(GRADE_MARKS.values())
        if table.count(mark) != grades[mark]
    ]
    return {"charts_absent_or_old": wrong, "grades_that_differ_in_section_5": differ}
