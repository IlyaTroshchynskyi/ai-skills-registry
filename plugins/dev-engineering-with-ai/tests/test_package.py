"""What the plugin publishes: manifests, licences, language, privacy, the skill's own promises."""
import json
import re
import sys
from pathlib import Path

from helpers import ROOT, SKILL_DIR

REPOSITORY = ROOT.parent.parent
REPOSITORY_ADDRESS = "IlyaTroshchynskyi/ai-skills-registry"
NAME = "dev-engineering-with-ai"
CYRILLIC = re.compile(r"[А-Яа-яЁё]")
# A copy of the regex in plugins/audit/tests/test_package.py: change every copy together.
PRIVATE = re.compile(r"nix-sdlc|harness_development|troshchynskyi|PycharmProjects|IntervAI|crewai-university"
                     r"|docs/superpowers/plans|calibration\.md|gmail\.com"
                     r"|ai_assistant_langchain|langchain-assistant|aiobotocore|table-split|relational-schema"
                     r"|T06\.3|\bM06\b|evals\.md|dynamodb-over", re.IGNORECASE)
SHIPPED_SUFFIXES = {".md", ".js", ".py", ".json", ".tmpl"}
DESCRIPTION_LIMIT = 1024
MAX_SCRIPT_LINES = 400


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def shipped_files() -> list[Path]:
    # Output of `claude plugin eval` runs: ignored by git, so never published.
    eval_results = ("evals", "system-design", "results")
    return [path for path in ROOT.rglob("*") if path.is_file() and path.suffix in SHIPPED_SUFFIXES
            and path.relative_to(ROOT).parts[:3] != eval_results]


def split_frontmatter(path: Path) -> tuple[str, str]:
    _, front, body = read(path).split("---\n", 2)
    return front, body


def test_marketplace_and_manifest_describe_one_plugin() -> None:
    market = json.loads(read(REPOSITORY / ".claude-plugin" / "marketplace.json"))
    plugin = json.loads(read(ROOT / ".claude-plugin" / "plugin.json"))

    entry = next(entry for entry in market["plugins"] if entry["name"] == NAME)

    assert (plugin["name"], entry["source"]) == (NAME, f"./plugins/{NAME}")
    assert entry["description"] == plugin["description"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", plugin["version"])
    assert not (ROOT / ".claude-plugin" / "marketplace.json").exists()


def test_readmes_explain_install_from_this_repository() -> None:
    for readme in (ROOT / "README.md", REPOSITORY / "README.md"):
        text = read(readme)
        assert f"claude plugin marketplace add {REPOSITORY_ADDRESS}" in text, readme
        assert f"{NAME}@troshchynskyi-plugins" in text and f"/{NAME}:mr-map-review" in text, readme


def test_borrowed_files_keep_their_licence() -> None:
    notices = read(ROOT / "THIRD_PARTY_NOTICES.md")
    borrowed = re.findall(r"^\| `(skills/[^`]+)`", notices, re.MULTILINE)

    assert read(ROOT / "LICENSE") == read(REPOSITORY / "LICENSE")
    assert "Apache License" in read(SKILL_DIR / "LICENSE") and "Version 2.0" in read(SKILL_DIR / "LICENSE")
    assert len(borrowed) == 3
    for name in borrowed:
        text = read(ROOT / name)
        assert "Copyright 2026 Google LLC" in text and "Modified by" in text, name


def test_every_file_the_skill_names_exists() -> None:
    text = read(SKILL_DIR / "SKILL.md")

    paths = set(re.findall(r"\$\{CLAUDE_SKILL_DIR\}/([\w./-]+)", text))

    assert paths == {"scripts/collect_change.py", "scripts/build_page.py"}
    assert all((SKILL_DIR / path).is_file() for path in paths)


def test_only_the_user_starts_the_skill() -> None:
    front, body = split_frontmatter(SKILL_DIR / "SKILL.md")

    description = re.search(r"^description: (.+)$", front, re.MULTILINE).group(1)

    assert re.search(r"^name: mr-map-review$", front, re.MULTILINE)
    assert re.search(r"^disable-model-invocation: true$", front, re.MULTILINE)
    assert "Only you start the skill" in read(ROOT / "README.md")
    assert len(description) <= DESCRIPTION_LIMIT
    assert "before reading its diff" in description and "Not a code review" in description
    assert len(body.splitlines()) < 150


def test_scripts_are_short_and_need_no_packages() -> None:
    scripts = list((ROOT / "skills").rglob("*.py"))

    modules = {name.split(".")[0] for script in scripts
               for name in re.findall(r"^(?:from|import) ([\w.]+)", read(script), re.MULTILINE)}

    assert scripts and all(len(read(script).splitlines()) <= MAX_SCRIPT_LINES for script in scripts)
    assert modules - {"change", "page", "common", "model"} <= sys.stdlib_module_names


def test_scripts_run_isolated_and_without_a_prompt() -> None:
    front, body = split_frontmatter(SKILL_DIR / "SKILL.md")

    commands = re.findall(r"^(python3 .*\.py) ", body, re.MULTILINE)

    assert len(commands) == 2
    assert all(command.startswith("python3 -I ${CLAUDE_SKILL_DIR}/scripts/") for command in commands)
    assert all(f"Bash({command} *)" in front for command in commands)


def test_format_reference_shows_a_map_that_parses() -> None:
    reference = read(SKILL_DIR / "references" / "map-format.md")

    example = json.loads(reference.split("```json\n")[1].split("```")[0])

    assert set(example) == {"title", "layers", "edges", "mismatches", "steps"}
    assert "The graph holds 18 blocks." in reference
    assert "3 to 6 layers" in reference and "4 to 8 steps" in reference
    checks = read(SKILL_DIR / "scripts" / "page" / "checks.py")
    limits = {"MAX_LAYERS": 6, "MAX_BLOCKS": 18, "MIN_STEPS": 4, "MAX_STEPS": 8}
    assert all(f"\n{name} = {limit}\n" in checks for name, limit in limits.items())


def test_everything_shipped_is_in_english() -> None:
    leftovers = [f"{path.relative_to(ROOT)}:{number}" for path in shipped_files()
                 if "tests" not in path.relative_to(ROOT).parts
                 for number, line in enumerate(read(path).splitlines(), 1) if CYRILLIC.search(line)]

    assert not leftovers, leftovers
    assert '<html lang="en">' in read(SKILL_DIR / "assets" / "index.tmpl")
    assert "**The texts of the page are in the user's language**" in read(SKILL_DIR / "SKILL.md")


def read_mark_kinds() -> list[str]:
    source = read(SKILL_DIR / "scripts" / "page" / "highlight.py")
    return re.findall(r'"(\w+)"', source.split("\nKINDS = (")[1].split(")")[0])


def read_palettes() -> dict[str, dict[str, str]]:
    template = read(SKILL_DIR / "assets" / "index.tmpl")
    light, dark = (template.split(selector)[1].split("\n  }")[0]
                   for selector in ("\n  :root {", '\n  :root[data-theme="dark"] {'))
    colour = re.compile(r"(--[\w-]+): (#[0-9a-f]{6}|rgba\([^)]+\));")
    return {"dark": dict(colour.findall(dark)), "light": dict(colour.findall(light))}


def mix_colours(tint: str, ground: str) -> str:
    *shares, opacity = (float(number) for number in re.findall(r"[\d.]+", tint))
    under = [int(ground[start:start + 2], 16) for start in (1, 3, 5)]
    mixed = [round(share * opacity + base * (1 - opacity)) for share, base in zip(shares, under, strict=True)]
    return "#" + "".join(f"{share:02x}" for share in mixed)


def compute_brightness(colour: str) -> float:
    shares = [int(colour[start:start + 2], 16) / 255 for start in (1, 3, 5)]
    red, green, blue = (share / 12.92 if share <= 0.04045 else ((share + 0.055) / 1.055) ** 2.4 for share in shares)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def test_both_themes_name_every_colour_and_no_colour_stands_outside_them() -> None:
    palettes = read_palettes()
    template = read(SKILL_DIR / "assets" / "index.tmpl")

    outside = re.findall(r"#[0-9a-fA-F]{6}\b|rgba?\(", template.split("  * { box-sizing")[1])

    assert palettes["dark"].keys() == palettes["light"].keys() and len(palettes["dark"]) > 30
    assert not outside, outside
    assert all(f"pre .mark-{kind} {{ color: var(--code-{kind}); }}" in template for kind in read_mark_kinds())


def test_text_is_readable_in_both_themes() -> None:
    pairs = [(ink, ground) for ink in ("--ink", "--ink-2", "--ink-3", "--accent", "--added", "--deleted")
             for ground in ("--bg", "--surface", "--card", "--node", "--node-selected")]
    pairs += [("--warning", "--warning-fill"), ("--ink-2", "--warning-fill"), ("--code-ink", "--code"),
              ("--code-added-ink", "added lines"), ("--code-deleted-ink", "deleted lines"), ("--ink", "--panel")]
    pairs += [(ink, ground) for ink in ("--code-ink", *(f"--code-{kind}" for kind in read_mark_kinds()))
              for ground in ("--code", "added lines", "deleted lines")]
    weak = []
    for theme, palette in read_palettes().items():
        palette["added lines"] = mix_colours(palette["--code-added"], palette["--code"])
        palette["deleted lines"] = mix_colours(palette["--code-deleted"], palette["--code"])
        for ink, ground in pairs:
            darker, lighter = sorted(map(compute_brightness, (palette[ink], palette[ground])))
            contrast = (lighter + 0.05) / (darker + 0.05)
            if contrast < 4.5:
                weak.append(f"{theme}: {ink} on {ground} {contrast:.1f}")

    assert not weak, weak


def test_nothing_private_is_published() -> None:
    leaks = [f"{path.relative_to(ROOT)}:{number}" for path in shipped_files() if path.name != "test_package.py"
             for number, line in enumerate(read(path).splitlines(), 1)
             if PRIVATE.search(line.replace(REPOSITORY_ADDRESS, ""))
             and "Illia Troshchynskyi" not in line and "troshchynskyi-plugins" not in line]

    assert not leaks, leaks
