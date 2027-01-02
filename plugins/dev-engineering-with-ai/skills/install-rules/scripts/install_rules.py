"""Show the rules of this plugin and copy them into a project's .claude/rules/.

    install_rules.py list                       every rule, its state in the project and when it loads there
    install_rules.py show comments              the plugin's text
    install_rules.py copy common naming-python  rules or whole groups; never overwrites
    install_rules.py diff services              what replace would change
    install_rules.py replace services           takes the plugin's text, keeps the paths of the copy
"""

from __future__ import annotations

import argparse
import difflib
import os
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

RULES_FOLDER = Path(__file__).resolve().parents[3] / "rules"
COMMON_GROUP = "common"
SKIPPED_FOLDERS = {"node_modules", "venv", "__pycache__", "dist", "build", "target", "vendor"}
ANY_DEPTH = "(?:.*/)?"
GLOB_TOKENS = {"**/": ANY_DEPTH, "**": ".*", "*": "[^/]*", "?": "[^/]", "{": "(?:", "}": ")"}
PATHS_IN_LINE = re.compile(r"(?:\{(?:[^{}]|\{[^{}]*\})*\}|[^,{}])+")


class ExpectedError(Exception):
    """Something the user can fix. The message says what."""


@dataclass(frozen=True)
class Rule:
    name: str
    group: str
    text: str

    @property
    def base_name(self) -> str | None:
        return None if self.group == COMMON_GROUP else self.name.removesuffix(f"-{self.group}")


@dataclass(frozen=True)
class Copy:
    """A place of a rule in the project, with the text that lies there now, if any."""

    path: Path
    text: str | None

    def build_updated_text(self, rule: Rule) -> str:
        own_front, _ = split_frontmatter(self.text)
        plugin_front, body = split_frontmatter(rule.text)
        return (own_front or plugin_front) + body

    def name_state(self, rule: Rule) -> str:
        if self.text is None:
            return "new"
        same = split_frontmatter(self.text)[1].strip() == split_frontmatter(rule.text)[1].strip()
        return "same" if same else "differs"


def split_frontmatter(text: str) -> tuple[str, str]:
    front = re.match(r"---[ \t]*\n.*?^---[ \t]*\n", text, re.DOTALL | re.MULTILINE)
    return (front.group(0), text[front.end():]) if front else ("", text)


def read_title(text: str) -> str:
    title = re.search(r"^# (.+)$", split_frontmatter(text)[1], re.MULTILINE)
    return title.group(1) if title else ""


def read_paths(text: str) -> list[str]:
    front = [re.sub(r"(^|\s)#.*", "", line).rstrip() for line in split_frontmatter(text)[0].splitlines()[1:-1]]
    block = re.search(r"^paths:(.*(?:\n[ \t-].*)*)", "\n".join(filter(None, front)), re.MULTILINE)
    if not block:
        return []
    value = block.group(1).strip()
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1]
    lines = [re.sub(r"^\s*-\s+", "", line) for line in value.splitlines()]
    listed = [path.strip(" \t\"'") for line in lines for path in PATHS_IN_LINE.findall(line)]
    return [path for path in listed if path]


def compile_glob(pattern: str) -> re.Pattern[str]:
    """Claude Code reads a pattern as .gitignore does: case does not matter, a folder stands for all its files, and a
    name without a slash before it is looked for at any depth."""
    glob = pattern.removesuffix("/**")
    contents = "/.*" if glob.endswith("/") else "(?:/.*)?"
    glob = glob.rstrip("/")
    depth, parts = 0, [] if "/" in glob else [ANY_DEPTH]
    for token in re.findall(r"\*\*/|\*\*|\[[^\]/]+\]|.", glob.removeprefix("/")):
        depth += (token == "{") - (token == "}")
        if token == "," and depth > 0:
            parts.append("|")
        elif len(token) > 2 and token.startswith("["):
            parts.append(token)
        else:
            parts.append(GLOB_TOKENS.get(token, re.escape(token)))
    try:
        return re.compile("".join([*parts, contents]), re.IGNORECASE)
    except re.error:
        return re.compile(re.escape(pattern))


def find_project() -> Path:
    """The root of the repository. Git is not asked: it refuses a folder of another user, as in a container."""
    here, home = Path.cwd(), Path.home().resolve()
    project = next((folder for folder in (here, *here.parents) if (folder / ".git").exists()), here)
    if project.resolve() == home:
        project = here
    if project.resolve() == home:
        raise ExpectedError("This is your home folder. Run the command from the folder of a project.")
    return project


def list_project_files(project: Path) -> list[str]:
    command = ["git", "-c", "core.fsmonitor=false", "-C", str(project), "ls-files", "-z"]
    try:
        output = b"".join(subprocess.run([*command, *options], check=True, capture_output=True).stdout
                          for options in (["--cached", "--recurse-submodules"], ["--others", "--exclude-standard"]))
    except (OSError, subprocess.CalledProcessError):
        output = b""
    files = sorted(set(filter(None, os.fsdecode(output).split("\0"))))
    if not files:
        for folder, subfolders, names in os.walk(project):
            subfolders[:] = [name for name in subfolders if name not in SKIPPED_FOLDERS and not name.startswith(".")]
            files += [(Path(folder) / name).relative_to(project).as_posix() for name in names]
    return files


def read_rules() -> list[Rule]:
    return [Rule(path.stem, path.parent.name, path.read_text(encoding="utf-8"))
            for path in sorted(RULES_FOLDER.glob("*/*.md"))]


def pick_rules(names: list[str], rules: list[Rule]) -> list[Rule]:
    wanted = {name.removesuffix(".md") for name in names}
    known = [rule.name for rule in rules] + sorted({rule.group for rule in rules})
    unknown = sorted(wanted - set(known))
    if unknown:
        raise ExpectedError(f"No such rule or group: {', '.join(unknown)}. There are: {', '.join(known)}.")
    return [rule for rule in rules if wanted & {rule.name, rule.group}]


def list_rule_files(project: Path) -> list[Path]:
    """The project's rules, also behind links. A folder is visited once: links can form a loop."""
    visited, files = set(), []
    for folder, subfolders, names in os.walk(project / ".claude" / "rules", followlinks=True):
        real_folder = os.path.realpath(folder)
        if real_folder in visited:
            subfolders.clear()
            continue
        visited.add(real_folder)
        files += [Path(folder) / name for name in names if name.endswith(".md")]
    return sorted((path for path in files if path.is_file()), key=lambda path: (len(path.parts), path))


def read_copy(path: Path) -> Copy:
    try:
        return Copy(path, path.read_text(encoding="utf-8-sig"))
    except UnicodeDecodeError:
        raise ExpectedError(f"{path} is not in UTF-8. Save it in UTF-8 and run the command again.") from None


def find_copies(project: Path, rule: Rule) -> list[Copy]:
    copies = [read_copy(path) for path in list_rule_files(project) if path.stem == rule.name]
    return copies or [Copy(project / ".claude" / "rules" / f"{rule.name}.md", None)]


def write_copy(project: Path, path: Path, text: str) -> None:
    real_path = path.resolve()
    if not real_path.is_relative_to(project.resolve()):
        raise ExpectedError(f"{path} is a link to {real_path}, outside the project. Nothing was written there.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def describe_loading(text: str, files: list[str]) -> str:
    paths = read_paths(text)
    if set(paths) <= {"**"}:
        return "loads in every session"
    patterns = [compile_glob(path) for path in paths]
    matches = [name for name in files if any(pattern.fullmatch(name) for pattern in patterns)]
    if not matches:
        return "loads for no file of this project"
    folders = Counter(name.split("/")[0] if "/" in name else "root" for name in matches)
    places = ", ".join(f"{folder} {count}" for folder, count in folders.most_common())
    return f"loads for {len(matches)} file{'s' if len(matches) > 1 else ''}: {places}"


def show_list(project: Path, rules: list[Rule]) -> None:
    files = list_project_files(project)
    print(f"Project: {project}")
    group = None
    for rule in rules:
        if rule.group != group:
            group = rule.group
            print(f"\n{group}")
        copies = find_copies(project, rule)
        for copy in copies:
            print(f"  {rule.name:<14} {copy.name_state(rule):<8} {read_title(rule.text)}")
            print(f"      {describe_loading(copy.text or rule.text, files)}")
            if len(copies) > 1:
                print(f"      lies in {copy.path.relative_to(project)}")
        if rule.base_name:
            print(f"      adds to {rule.base_name}")
    names = {rule.name for rule in rules}
    others = [path for path in list_rule_files(project) if path.stem not in names]
    if others:
        print("\nOther rules of the project")
    for path in others:
        title = read_title(path.read_text(encoding="utf-8-sig", errors="replace"))
        print(f"  {path.relative_to(project / '.claude' / 'rules')}: {title}")
    nested = [name for name in files if re.search(r"/\.claude/rules/.*\.md$", name)]
    if nested:
        print("\nRules of folders inside the project")
    for name in nested:
        print(f"  {name}")


def copy_rules(project: Path, picked: list[Rule]) -> None:
    for rule, copies in [(rule, find_copies(project, rule)) for rule in picked]:
        for copy in copies:
            state = copy.name_state(rule)
            if state == "new":
                write_copy(project, copy.path, rule.text)
                print(f"{rule.name}: copied to {copy.path}")
            else:
                print(f"{rule.name}: already the same" if state == "same" else
                      f"{rule.name}: left alone, {copy.path} differs from the plugin's")
    present = {path.stem for path in list_rule_files(project)}
    for rule in picked:
        if rule.base_name and rule.base_name not in present:
            print(f"{rule.name} adds to {rule.base_name}, and the project does not have it: copy it too")


def show_rules(_: Path, picked: list[Rule]) -> None:
    print("\n".join(rule.text for rule in picked), end="")


def show_diff(project: Path, picked: list[Rule]) -> None:
    for rule, copy in [(rule, copy) for rule in picked for copy in find_copies(project, rule)]:
        if copy.name_state(rule) != "differs":
            print(f"{rule.name}: {'not in the project' if copy.text is None else 'already the same'}")
            continue
        name = str(copy.path.relative_to(project))
        print("\n".join(difflib.unified_diff(copy.text.splitlines(), copy.build_updated_text(rule).splitlines(),
                                             f"{name} (project)", f"{name} (plugin)", lineterm="")))


def replace_rules(project: Path, picked: list[Rule]) -> None:
    for rule, copies in [(rule, find_copies(project, rule)) for rule in picked]:
        copy, *others = copies
        state = copy.name_state(rule)
        if others:
            places = ", ".join(str(copy.path) for copy in copies)
            print(f"{rule.name}: left alone, the project has it in several places: {places}")
        elif state == "differs":
            write_copy(project, copy.path, copy.build_updated_text(rule))
            print(f"{rule.name}: replaced in {copy.path}")
        else:
            print(f"{rule.name}: already the same" if state == "same" else f"{rule.name}: not in the project, use copy")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    actions = {"show": show_rules, "copy": copy_rules, "diff": show_diff, "replace": replace_rules}
    for name in actions:
        commands.add_parser(name).add_argument("names", nargs="+", help="names of rules or groups")
    arguments = parser.parse_args()
    sys.stdout.reconfigure(errors="backslashreplace")
    try:
        project, rules = find_project(), read_rules()
        if arguments.command == "list":
            show_list(project, rules)
        else:
            actions[arguments.command](project, pick_rules(arguments.names, rules))
    except (ExpectedError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
