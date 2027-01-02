"""The calculation sheet, the documents and the diagrams of system-design. No network, no draw.io plugin."""
import copy
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from helpers import ROOT

SKILL_DIR = ROOT / "skills" / "system-design"
SCRIPT = SKILL_DIR / "scripts" / "design.py"
sys.path.insert(0, str(SKILL_DIR / "scripts"))

from model.checks import check_design, check_sheet_shape, list_notes  # noqa: E402
from model.diagrams import draw_all  # noqa: E402
from model.documents import draw_blocks, draw_table, fill_blocks, fill_values, write_estimates  # noqa: E402
from model.errors import ExpectedError  # noqa: E402
from model.sheet import FormulaError, evaluate_formula, evaluate_sheet, price_amount, rank_assumptions  # noqa: E402
from model.wording import DEFAULT_WORDS, format_number, format_percent, format_result, spell_formula  # noqa: E402

PHOTO_SERVICE = json.loads((ROOT / "tests" / "photo_service.json").read_text(encoding="utf-8"))
DECISION = ("# 0001. One database\n\n- Status: proposed\n\n## Context\n\n## Options considered\n\n## Decision\n\n"
            "## Consequences\n")


@pytest.fixture
def design() -> dict:
    return copy.deepcopy(PHOTO_SERVICE)


def read_starting_sheet() -> dict:
    return json.loads((SKILL_DIR / "assets" / "design.json").read_text(encoding="utf-8"))


def read_architecture_template() -> str:
    text = (SKILL_DIR / "references" / "output.md").read_text(encoding="utf-8")
    template = re.search(r"```markdown\n(# <Name>.*?)```", text, re.DOTALL).group(1)
    return re.sub(r"<[A-Z][^<>]*>", "Text.", template)


def run_script(command: str, path: Path, *changes: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(SCRIPT), command, str(path), *changes], capture_output=True,
                          text=True)


def write_project(folder: Path, design: dict) -> Path:
    path = folder / "docs" / "architecture" / "design.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(design), encoding="utf-8")
    (folder / "docs" / "architecture.md").write_text(read_architecture_template(), encoding="utf-8")
    (folder / "docs" / "decisions").mkdir()
    (folder / "docs" / "decisions" / "0001-one-database.md").write_text(DECISION, encoding="utf-8")
    return path


def test_photo_service_gives_the_numbers_of_the_worked_example(design: dict) -> None:
    sheet = evaluate_sheet(design)

    assert not sheet.problems and not sheet.missing
    assert round(sheet.results["peak_rps"]) == 38_194
    assert (sheet.results["machines"], sheet.results["cache_nodes"]) == (60, 16)
    assert round(sheet.results["database_gb"]) == 16_700
    assert sheet.results["monthly_cost"] == pytest.approx(283_000, rel=0.005)


def test_one_changed_answer_changes_everything_that_follows(design: dict) -> None:
    before = evaluate_sheet(design).results
    design["values"]["monthly_users"]["value"] /= 10

    after = evaluate_sheet(design).results

    assert after["peak_rps"] == pytest.approx(before["peak_rps"] / 10)
    assert after["machines"] == 6
    assert after["monthly_cost"] < before["monthly_cost"] / 3


@pytest.mark.parametrize(("amount", "expected"), [(0, 0), (5, 10), (10, 20), (15, 25), (110, 110.5)])
def test_tiers_price_only_the_amount_inside_them(amount: float, expected: float) -> None:
    price = {"tiers": [[10, 2], [100, 1], [None, 0.05]]}

    assert price_amount(amount, price) == pytest.approx(expected)


@pytest.mark.parametrize("formula", [
    "__import__('os').system('true')", "open('x')", "users.real", "[users]", "lambda: 1", "'a' * 9", "users if 1 else 2",
    "cost(users)", "cost(users, nothing)", "min(users, key=abs)", "1 / 0", "9 ** 999", "((9.0 ** 99) ** 99) ** 99",
    "(-8) ** 0.5", "log(0)", "min()", "True + 1", "1 +", "", "(" * 500 + "1" + ")" * 500,
])
def test_formulas_outside_arithmetic_are_refused(formula: str) -> None:
    with pytest.raises(FormulaError):
        evaluate_formula(formula, {"users": 5}, {})


def test_problems_of_the_sheet_name_the_value() -> None:
    values = {"a": {"formula": "b"}, "b": {"formula": "a"}, "c": {"formula": "a + 1"}, "d": {"formula": "nowhere"},
              "open": {"value": None}, "late": {"formula": "open * 2"}}

    sheet = evaluate_sheet({"values": values})

    assert sheet.problems == ["d: there is no value nowhere.", "These values need each other: a, b."]
    assert sheet.missing == ["open"] and "late" not in sheet.results


def test_assumptions_that_break_a_goal_come_first(design: dict) -> None:
    ranking = rank_assumptions(design, evaluate_sheet(design).results)

    assert {row["name"] for row in ranking[:3]} == {"cpu_ms", "view_kb", "reserve"}
    assert ranking[0]["effects"].keys() >= {"monthly_cost"} and ranking[0]["breaks"] == (1.5, "Budget")
    assert ranking[-1]["effects"] == {} and ranking[-1]["breaks"] is None


def test_large_share_is_tried_lower_instead_of_above_the_whole(tmp_path: Path, design: dict) -> None:
    design["values"]["checked_share"]["value"] = 0.9
    design["values"]["reserve"]["value"] = 1.5
    path = write_project(tmp_path, design)

    rows = {row["name"]: row for row in rank_assumptions(design, evaluate_sheet(design).results)}
    run_script("build", path)
    shown = run_script("show", path, "checked_share=1")

    assert rows["checked_share"]["tried"] == pytest.approx(0.75) and not rows["checked_share"]["is_higher"]
    assert rows["checked_share"]["effects"]["monthly_cost"] < 0
    assert rows["reserve"]["is_higher"] and rows["reserve"]["tried"] == pytest.approx(1.8)
    line = next(line for line in (path.parent / "assumptions.md").read_text(encoding="utf-8").splitlines()
                if line.startswith("| Share of photos"))
    assert "| 75%: Everything together: -" in line
    assert "Assumption checked_share at ≈83.3%: " in shown.stdout or "checked_share" not in shown.stdout


def test_a_share_is_never_tried_above_the_whole(design: dict) -> None:
    design["values"]["checked_share"]["value"] = 0.9
    design["values"]["budget_limit"]["value"] = 10_000_000
    design["goals"] = [{"label": "Half is free", "actual": "checked_share", "limit": "whole", "rule": "at most"}]
    design["values"]["whole"] = {"label": "Whole", "section": "cost", "unit": "%", "value": 1, "source": "answer 1"}

    ranking = rank_assumptions(design, evaluate_sheet(design).results)

    assert next(row for row in ranking if row["name"] == "checked_share")["breaks"] is None


def test_what_if_shows_another_result_and_keeps_the_file(tmp_path: Path, design: dict) -> None:
    path = write_project(tmp_path, design)
    before = path.read_bytes()

    shown = run_script("show", path, "monthly_users=100000000")
    refused = [run_script("show", path, change) for change in ("machines=5", "nothing=5", "cpu_ms=much")]

    assert "What if monthly_users is 1e+08?" in shown.stdout and "Goal Budget: NOT MET" in shown.stdout
    assert path.read_bytes() == before
    assert all(run.returncode == 1 for run in refused)
    assert run_script("build", path, "cpu_ms=5").returncode == 2


@pytest.mark.parametrize(("number", "language", "expected"), [
    (38_194.4, "en", "≈38,200"), (60, "en", "60"), (0.0057, "en", "0.0057"), (1234.5, "ru", "≈1\u202f230"),
    (2.5, "de", "2,5"), (0, "en", "0"), (-1500, "en", "-1,500"), (12_000_000_000, "en", "12,000,000,000"),
])
def test_numbers_are_rounded_for_a_reader(number: float, language: str, expected: str) -> None:
    assert format_number(number, language) == expected


@pytest.mark.parametrize(("share", "expected"), [
    (0.9995, "99.95%"), (0.9996000599, "99.96%"), (0.99999, "99.999%"), (0.4, "40%"), (1, "100%"), (0.015, "1.5%"),
    (0.0004, "0.04%"), (0.0025, "0.25%"), (0.0133333, "≈1.33%"), (0, "0%"), (1.5, "150%"),
])
def test_percent_keeps_its_nines(share: float, expected: str) -> None:
    assert format_percent(share, "en") == expected


def test_money_has_its_sign_in_front() -> None:
    assert format_result(283_244, {"unit": "$"}, "en") == "≈$283,000"
    assert format_result(300_000, {"unit": "€"}, "en") == "€300,000"
    assert format_result(75.84, {"unit": "$"}, "en") == "≈$76"
    assert format_result(2.56, {"unit": "$"}, "ru") == "$2,56"


def test_formula_is_spelled_with_numbers_and_the_same_order_of_operations(design: dict) -> None:
    results = evaluate_sheet(design).results

    assert spell_formula("daily_users * (reads_per_user + writes_per_user) / 86400", results, design) \
        == "20,000,000 × (50 + 5) ÷ 86,400"
    assert spell_formula("100 / (2 * 5) - (3 - 1)", results, design) == "100 ÷ (2 × 5) − (3 − 1)"
    assert spell_formula("cost(ceil(1.5), cache_node)", results, design) \
        == "rounded up(1.5) × $0.84 (cache.r7g.2xlarge hour)"


@pytest.mark.parametrize(("change", "message"), [
    (lambda d: d["values"]["cpu_ms"].pop("check"), "Value cpu_ms: check is missing."),
    (lambda d: d["values"]["cpu_ms"].update(source="I think"), "Value cpu_ms: source has to be"),
    (lambda d: d["values"]["node_gb"].pop("source"), "Value node_gb: source has to be"),
    (lambda d: d["values"]["node_gb"].update(source="choice"), "Value node_gb: why is missing."),
    (lambda d: d["goals"][0].pop("actual"), "Goal Budget: actual is missing."),
    (lambda d: d["answers"][4].update(source="assumption", check="Ask"), "Value monthly_users: answer 5 is a guess"),
    (lambda d: d["values"].update(budget_limit={"label": "Budget", "section": "cost", "unit": "$", "formula": "3e5"}),
     "Value budget_limit: this formula is only a number"),
    (lambda d: d["values"]["budget_limit"].update(unit="€"), "Goal Budget: the two sides have different units: $, €."),
    (lambda d: d["values"]["cache_cost"].update(unit="€"), "Value cache_cost: mixes $ into €."),
    (lambda d: d["values"]["monthly_cost"].update(unit="€"), "Value monthly_cost: mixes $ into €."),
    (lambda d: d["prices"]["cache_node"].pop("currency"), "Price cache_node: currency has to be one of"),
    (lambda d: d.update(title=" "), "title is empty"),
    (lambda d: d["key_values"].clear(), "key_values is empty"),
    (lambda d: d["budget"].clear(), "budget is empty"),
    (lambda d: d["goals"].clear(), "goals is empty"),
    (lambda d: d["choices"].clear(), "choices is empty"),
    (lambda d: d["system"]["deployment"]["places"].append({"id": "moderation", "name": "Google"}),
     "Place moderation: a person or an external system has the same id."),
    (lambda d: d["system"]["deployment"]["links"][0].update(what=""),
     "Deployment link user to cdn_edge: what is missing."),
    (lambda d: d["system"]["external"][0].pop("technology"), "Element moderation: technology is missing."),
    (lambda d: d["values"]["machines"].update(value=3), "Value machines: needs a formula or a value"),
    (lambda d: d["prices"]["cache_node"].update(source="memory"), "Price cache_node: needs the address"),
    (lambda d: d["prices"]["cdn_traffic"]["tiers"].reverse(), "Price cdn_traffic: the limits have to grow"),
    (lambda d: d["answers"].pop(6), "Questions without an answer: 7."),
    (lambda d: d["choices"][0].update(why=""), "Choice Photo delivery: why is missing."),
    (lambda d: d["values"]["cpu_ms"].update(value=None), "Values without a number: cpu_ms."),
    (lambda d: d["system"]["parts"][2].pop("why"), "Part app is built by the team: why is missing."),
    (lambda d: d["system"]["links"][0].update(to="nowhere"), "Link user to nowhere: there is no nowhere."),
    (lambda d: d["system"]["parts"].append({**d["system"]["parts"][0], "id": "lonely"}), "lonely has no link"),
    (lambda d: d["system"]["parts"].append({**d["system"]["parts"][0], "id": "lonely"}), "Part lonely is placed nowhere"),
    (lambda d: d["system"]["parts"][0].update(id="end"), "Element end: an id has small Latin letters"),
    (lambda d: d["system"]["deployment"]["places"][0].update(inside="ireland"), "without a circle"),
    (lambda d: d["goals"][0].update(rule="<="), 'rule has to be "at most"'),
    (lambda d: d["key_values"].append("nothing"), "key_values: there is no value nothing."),
])
def test_every_gap_in_the_design_is_named(design: dict, change, message: str) -> None:
    assert check_design(design) == []

    change(design)

    assert any(message in problem for problem in check_design(design)), check_design(design)


@pytest.mark.parametrize("broken", [None, [], {}, {"values": []}, {"values": {"a": 1}}, {"answers": [1]}])
def test_wrong_types_are_a_message_and_no_crash(broken) -> None:
    assert check_sheet_shape(broken)
    if isinstance(broken, dict):
        assert check_design({**PHOTO_SERVICE, **broken}) or broken == {}


@pytest.mark.parametrize("system", [{}, {"parts": 1}, {"parts": [1]}, {"deployment": []}, {"deployment": {"places": 5}}])
def test_wrong_types_in_the_system_are_a_message(design: dict, system: dict) -> None:
    design["system"] = {**design["system"], **system} if system else {}

    assert check_design(design)


def test_diagrams_show_every_part_and_every_link(design: dict) -> None:
    diagrams = draw_all(design)

    assert set(diagrams) == {"context", "containers", "deployment"}
    for part in design["system"]["parts"]:
        assert f"<b>{part['name']}</b><br/>[{part['technology']}]" in diagrams["containers"]
        assert part["name"] not in diagrams["context"]
        assert part["name"] in diagrams["deployment"]
    assert diagrams["containers"].count("-->|") == len(design["system"]["links"])
    assert diagrams["deployment"].count("subgraph") == diagrams["deployment"].count("  end\n")


def test_nested_places_do_not_get_the_layout_that_stacks_them(design: dict) -> None:
    diagrams = draw_all(design)

    assert "layout: dagre" in diagrams["context"] and "layout: dagre" in diagrams["containers"]
    assert diagrams["deployment"].startswith("flowchart TB\n")


def test_context_joins_the_links_of_our_parts(design: dict) -> None:
    context = draw_all(design)["context"]

    assert 'user -->|"Opens photos<br/>Uploads photos<br/>Feed, posts, likes"| the_system' in context
    assert context.count("-->") == 2


def test_texts_cannot_break_the_diagram(design: dict) -> None:
    design["system"]["parts"][0]["name"] = 'A "quoted" <b>name</b>\n| & more'

    containers = draw_all(design)["containers"]

    assert "A &quot;quoted&quot; &lt;b&gt;name&lt;/b&gt; | &amp; more" in containers


def test_texts_cannot_break_a_table() -> None:
    table = draw_table(["Price"], [["line\r\nbreak | bar 1\u202f230"]])

    assert table.splitlines()[2] == "| line break / bar 1\u202f230 |"


def test_words_of_the_documents_are_translated(design: dict) -> None:
    design["words"] = {"person": "Persona", "result": "Resultado", "assumption": "suposición"}
    results = evaluate_sheet(design).results

    assert "[Persona]" in draw_all(design)["context"]
    estimates = write_estimates(design, results)
    assert "Resultado" in estimates and "| suposición |" in estimates


def test_blocks_are_filled_again_and_the_text_around_them_stays(design: dict) -> None:
    results = evaluate_sheet(design).results
    blocks = draw_blocks(design, results, draw_all(design))
    text = "Before\n<!-- budget -->\nold\n<!-- /budget -->\nAfter\n"

    filled = fill_blocks(text, blocks)

    assert filled.startswith("Before\n") and filled.endswith("After\n") and "old" not in filled
    assert "| Everything together | ≈$283,000 |" in filled
    assert fill_blocks(filled, blocks) == filled
    with pytest.raises(ExpectedError, match="unknown blocks: bugdet"):
        fill_blocks("<!-- bugdet -->\n<!-- /bugdet -->", blocks)


def test_promise_that_only_a_test_can_show_stays_open(tmp_path: Path, design: dict) -> None:
    design["values"]["response_limit"] = {"label": "Answer", "section": "promises", "unit": "ms", "value": 300,
                                          "source": "answer 4"}
    design["goals"].append({"label": "Fast", "proof": "load test", "limit": "response_limit", "rule": "at most"})
    path = write_project(tmp_path, design)

    run_script("build", path)
    checked = run_script("check", path)

    assert checked.returncode == 0, checked.stderr
    architecture = (tmp_path / "docs" / "architecture.md").read_text(encoding="utf-8")
    assert "| Fast | 300 ms | load test | a test will show |" in architecture


def test_numbers_inside_sentences_follow_the_sheet(design: dict) -> None:
    results = evaluate_sheet(design).results
    text = "It costs <!-- =monthly_cost --><!-- / --> a month on <!-- =machines -->7<!-- / --> machines."

    filled = fill_values(text, design, results)

    assert re.sub(r"<!--.*?-->", "", filled) == "It costs ≈$283,000 a month on 60 machines."
    assert fill_values(filled, design, results) == filled
    with pytest.raises(ExpectedError, match="nothing"):
        fill_values("<!-- =nothing --><!-- / -->", design, results)


def test_conversion_may_be_a_formula_of_its_own(design: dict) -> None:
    design["values"]["hours_month"] = {"label": "Hours", "section": "cost", "unit": "h", "formula": "24 * 365 / 12"}

    assert check_design(design) == []


def test_prices_of_other_currencies_need_a_rate(design: dict) -> None:
    design["prices"]["cache_node"]["currency"] = "€"
    design["values"]["cache_cost_eur"] = {"label": "Cache", "section": "cost", "unit": "€",
                                          "formula": "cost(cache_nodes * 730, cache_node)"}
    design["values"]["rate"] = {"label": "Euro", "section": "cost", "unit": "$/€", "value": 1.1,
                                "source": "https://www.ecb.europa.eu"}
    design["values"]["cache_cost"]["formula"] = "cache_cost_eur * rate"

    assert check_design(design) == []
    estimates = write_estimates(design, evaluate_sheet(design).results)
    assert "× €0.84 (cache.r7g.2xlarge hour)" in estimates and "| €0.84 / hour |" in estimates
    design["values"]["cache_cost"]["formula"] = "cache_cost_eur"
    assert any("Value cache_cost: mixes € into $." in problem for problem in check_design(design))


def test_price_of_a_rejected_service_follows_the_answers(tmp_path: Path, design: dict) -> None:
    path = write_project(tmp_path, design)
    run_script("build", path)
    architecture = tmp_path / "docs" / "architecture.md"
    before = architecture.read_text(encoding="utf-8")
    design["values"]["monthly_users"]["value"] /= 10
    path.write_text(json.dumps(design), encoding="utf-8")

    run_script("build", path)

    assert "| do not take | <!-- =sign_in_cost -->≈$134,000<!-- / --> a month" in before
    assert "<!-- =sign_in_cost -->≈$17,600<!-- / --> a month" in architecture.read_text(encoding="utf-8")
    assert not any("sign_in_cost" in note for note in list_notes(design))


def test_notes_name_hidden_numbers_and_typed_prices(design: dict) -> None:
    assert not any("conversion" in note for note in list_notes(read_starting_sheet()))
    design["values"]["cores_needed"]["formula"] += " * 1.37 * 1000 / 1000"
    design["choices"][0]["why"] = "Only $69 a month"

    notes = list_notes(design)

    assert any("cores_needed (1.37)" in note for note in notes)
    assert any(note.startswith("Prices typed by hand") and "Photo delivery" in note for note in notes)


def test_values_in_the_prose_count_as_used(design: dict) -> None:
    notes = list_notes(design, "On average <!-- =average_rps --><!-- / --> a second.")

    assert any("requests_in_flight, fanout_peak" in note for note in notes)
    assert not any("average_rps" in note for note in notes)


def test_notes_name_unused_values_and_long_labels(design: dict) -> None:
    assert list_notes(design)[-1] == ("Nothing uses these values: average_rps, requests_in_flight, fanout_peak. "
                                      "Remove them unless a reader needs them.")
    design["system"]["links"][0]["what"] = "Opens and closes payment pages, compares payments"

    assert any("Opens and closes payment pages" in note for note in list_notes(design))


def test_check_finds_dead_links_and_old_drawings(tmp_path: Path, design: dict) -> None:
    path = write_project(tmp_path, design)
    architecture = tmp_path / "docs" / "architecture.md"
    links = "[a](architecture/estimates.md#load) [b](<gone file.md>) [c](https://x.y/z) [d](#here)\n"
    architecture.write_text(architecture.read_text(encoding="utf-8") + links, encoding="utf-8")
    run_script("build", path)
    (path.parent / "diagrams" / "context.drawio").write_text("", encoding="utf-8")

    checked = run_script("check", path)

    assert checked.stderr.splitlines() == [
        "- architecture.md links to gone file.md, which is not there.",
        "- context.drawio is older than context.mmd: run design.py drawio again."]


def test_check_finds_numbers_that_a_reader_would_miss(tmp_path: Path, design: dict) -> None:
    path = write_project(tmp_path, design)
    architecture = tmp_path / "docs" / "architecture.md"
    text = architecture.read_text(encoding="utf-8") + "It costs <!-- =monthly_cost --> or <!-- =Cost --><!-- / -->.\n"
    architecture.write_text(text, encoding="utf-8")
    decisions = tmp_path / "docs" / "decisions"
    (decisions / "0002-new.md").write_text("It costs <!-- =monthly_cost --><!-- / -->.", encoding="utf-8")
    (decisions / "0000-old.md").write_text("An old decision of the project.", encoding="utf-8")
    run_script("build", path)

    checked = run_script("check", path)

    assert checked.stderr.splitlines() == [
        "- 0002-new.md has marks for numbers, but design.json does not name it in decisions.",
        "- architecture.md: build cannot read the mark <!-- =monthly_cost -->.",
        "- architecture.md: build cannot read the mark <!-- =Cost -->."]


def test_work_of_others_is_never_overwritten(tmp_path: Path, design: dict) -> None:
    path = write_project(tmp_path, design)
    theirs = [path.parent / "estimates.md", path.parent / "diagrams" / "context.mmd"]
    theirs[1].parent.mkdir()
    for file in theirs:
        file.write_text("mine", encoding="utf-8")

    built = run_script("build", path)
    path.unlink()
    started = run_script("new", tmp_path / "docs")

    for run in (built, started):
        assert run.returncode == 1 and all(str(file) in run.stderr for file in theirs)
    assert all(file.read_text(encoding="utf-8") == "mine" for file in theirs)
    assert not path.exists() and not (path.parent / "assumptions.md").exists()


def test_design_can_start_again_over_its_own_files(tmp_path: Path, design: dict) -> None:
    path = write_project(tmp_path, design)
    run_script("build", path)
    path.unlink()

    started = run_script("new", tmp_path / "docs")

    assert started.returncode == 0, started.stderr


def test_built_files_say_so_in_the_first_line(tmp_path: Path, design: dict) -> None:
    path = write_project(tmp_path, design)
    run_script("build", path)

    for name in ("estimates.md", "assumptions.md"):
        first = (path.parent / name).read_text(encoding="utf-8").splitlines()[0]
        assert "Generated by design.py" in first and "Do not edit" in first


def test_second_build_leaves_unchanged_files_alone(tmp_path: Path, design: dict) -> None:
    path = write_project(tmp_path, design)
    run_script("build", path)

    again = run_script("build", path)

    assert "Wrote" not in again.stdout and "up to date" in again.stdout


def test_new_build_and_check_from_the_command_line(tmp_path: Path, design: dict) -> None:
    path = write_project(tmp_path, design)

    early = run_script("check", path)
    built = run_script("build", path)
    checked = run_script("check", path)

    assert early.returncode == 1 and "build again" in early.stderr
    assert built.returncode == 0, built.stderr
    assert checked.returncode == 0, checked.stderr
    written = {file.name for file in path.parent.rglob("*") if file.is_file()}
    assert written == {"design.json", "estimates.md", "assumptions.md", "context.mmd", "containers.mmd", "deployment.mmd"}


def test_check_finds_stale_documents_missing_decisions_and_missed_goals(tmp_path: Path, design: dict) -> None:
    path = write_project(tmp_path, design)
    run_script("build", path)
    design["values"]["budget_limit"]["value"] = 1000
    design["decisions"].append("0002-gone.md")
    path.write_text(json.dumps(design), encoding="utf-8")

    checked = run_script("check", path)

    assert checked.returncode == 1
    for message in ("estimates.md is older than design.json", "0002-gone.md", "Goal not met: Budget"):
        assert message in checked.stderr


def test_new_never_overwrites_a_design(tmp_path: Path) -> None:
    started = run_script("new", tmp_path / "docs")
    path = tmp_path / "docs" / "architecture" / "design.json"
    path.write_text("mine", encoding="utf-8")

    again = run_script("new", tmp_path / "docs")

    assert started.returncode == 0 and again.returncode == 1
    assert path.read_text(encoding="utf-8") == "mine"


def test_starting_sheet_is_valid_and_waits_for_answers(tmp_path: Path) -> None:
    run_script("new", tmp_path)
    path = tmp_path / "architecture" / "design.json"
    design = json.loads(path.read_text(encoding="utf-8"))

    shown = run_script("show", path)

    assert shown.returncode == 0, shown.stderr
    assert "Answered: 0 of 12" in shown.stdout and "monthly_users" in shown.stdout
    assert design["words"] == DEFAULT_WORDS


def test_without_the_drawio_plugin_the_script_says_how_to_get_it(tmp_path: Path, design: dict, monkeypatch) -> None:
    path = write_project(tmp_path, design)
    run_script("build", path)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "empty"))

    drawn = run_script("drawio", path)

    assert drawn.returncode == 1 and "claude plugin install drawio@drawio" in drawn.stderr


FAKE_NODE = """#!/bin/sh
echo "$@"
shift
for file in "$@"; do
  if grep -q BROKEN "$file"; then code=1; else cp "$file" "${file%.mmd}.drawio"; fi
done
exit ${code:-0}
"""


@pytest.fixture
def converter(tmp_path: Path, monkeypatch) -> None:
    """Two versions of the plugin, and a node that copies each diagram and fails on those with BROKEN."""
    for version in ("1.9.0", "1.10.0"):
        script = tmp_path / "config/plugins/cache/drawio/drawio" / version / "skills/drawio/scripts/mermaid-to-drawio.js"
        script.parent.mkdir(parents=True)
        script.write_text("", encoding="utf-8")
    node = tmp_path / "bin" / "node"
    node.parent.mkdir()
    node.write_text(FAKE_NODE, encoding="utf-8")
    node.chmod(0o755)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.setenv("PATH", f"{node.parent}:/usr/bin:/bin")


def change_diagram(path: Path, design: dict, name: str) -> None:
    """The name of a place is only on the deployment, that of a person on all of them."""
    place = design["system"]["deployment"]["places"][0]
    place["name"] = name
    path.write_text(json.dumps(design), encoding="utf-8")
    assert run_script("build", path).returncode == 0


def test_drawings_changed_by_hand_are_kept(tmp_path: Path, design: dict, converter) -> None:
    path = write_project(tmp_path, design)
    run_script("build", path)
    run_script("drawio", path)
    diagrams = path.parent / "diagrams"
    for name in ("containers", "deployment"):
        (diagrams / f"{name}.drawio").write_text("mine", encoding="utf-8")

    unchanged = run_script("drawio", path)
    change_diagram(path, design, "Another cloud")
    refused = run_script("drawio", path)
    (diagrams / "deployment.drawio").rename(diagrams / "ours.drawio")
    drawn = run_script("drawio", path)

    assert unchanged.stdout == "The drawings are up to date.\n"
    assert refused.returncode == 1 and "deployment.drawio" in refused.stderr and "containers" not in refused.stderr
    assert drawn.returncode == 0 and "deployment.mmd" in drawn.stdout and "containers.mmd" not in drawn.stdout
    assert (diagrams / "containers.drawio").read_text(encoding="utf-8") == "mine"
    assert run_script("check", path).returncode == 0


def test_drawing_that_was_there_before_is_kept(tmp_path: Path, design: dict, converter) -> None:
    path = write_project(tmp_path, design)
    run_script("build", path)
    diagrams = path.parent / "diagrams"
    (diagrams / "context.drawio").write_text("mine", encoding="utf-8")
    (diagrams / "login.mmd").write_text("flowchart TB", encoding="utf-8")

    refused = run_script("drawio", path)
    (diagrams / "context.drawio").unlink()
    drawn = run_script("drawio", path)

    assert refused.returncode == 1 and "context.drawio" in refused.stderr
    assert drawn.returncode == 0 and "login.mmd" not in drawn.stdout


def test_one_broken_diagram_does_not_lock_the_others(tmp_path: Path, design: dict, converter) -> None:
    path = write_project(tmp_path, design)
    change_diagram(path, design, "BROKEN")

    failed = run_script("drawio", path)
    change_diagram(path, design, "AWS")
    drawn = run_script("drawio", path)

    assert failed.returncode == 1 and "stopped with code 1" in failed.stderr
    assert drawn.returncode == 0, drawn.stderr
    assert "deployment.mmd" in drawn.stdout and "context.mmd" not in drawn.stdout


def test_times_of_files_do_not_matter_after_a_clone(tmp_path: Path, design: dict, converter) -> None:
    path = write_project(tmp_path, design)
    run_script("build", path)
    run_script("drawio", path)
    for drawing in (path.parent / "diagrams").glob("*.drawio"):
        os.utime(drawing, (1, 1))

    fresh = run_script("check", path)
    change_diagram(path, design, "Another cloud")
    stale = run_script("check", path)

    assert fresh.returncode == 0, fresh.stderr
    assert stale.stderr == "- deployment.drawio is older than deployment.mmd: run design.py drawio again.\n"


def test_converter_of_the_newest_plugin_version_gets_the_diagrams(tmp_path: Path, design: dict, converter) -> None:
    path = write_project(tmp_path, design)
    run_script("build", path)

    drawn = run_script("drawio", path)

    assert drawn.returncode == 0, drawn.stderr
    assert "/1.10.0/" in drawn.stdout and "/1.9.0/" not in drawn.stdout
    assert all(f"{name}.mmd" in drawn.stdout for name in ("context", "containers", "deployment"))
