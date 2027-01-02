"""install_rules.py: what it shows about a project, what it copies and what it never overwrites by itself."""
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from helpers import ROOT, commit_all, run_git, write_files

SKILL = ROOT / "skills" / "install-rules"
SCRIPT = SKILL / "scripts" / "install_rules.py"
OWN_PATHS = '---\npaths:\n  - "backend/src/**/*service*.ts"\n---\n'


def read_rule(name: str) -> str:
    return next((ROOT / "rules").rglob(f"{name}.md")).read_text(encoding="utf-8")


def read_body(name: str) -> str:
    return read_rule(name).split("---\n", 2)[-1]


def run_script(project: Path, *arguments: str, code: int = 0, **environment: str) -> str:
    result = subprocess.run([sys.executable, "-I", str(SCRIPT), *arguments], cwd=project, text=True,
                            capture_output=True, env={**os.environ, **environment})
    assert result.returncode == code, result.stdout + result.stderr
    return result.stdout + result.stderr


def find_entry(listing: str, name: str) -> str:
    return re.search(rf"^  {name} .*(?:\n      .*)*", listing, re.MULTILINE).group(0)


@pytest.fixture
def project(tmp_path: Path) -> Path:
    folder = tmp_path / "shop"
    write_files(folder, {
        "backend/src/orders/service.ts": "", "backend/src/orders/refunds/service.ts": "",
        "backend/src/orders/repository.ts": "", "frontend/src/services/api.ts": "",
        "node_modules/lib/service.py": "", ".gitignore": "node_modules/\n",
    })
    run_git(folder, "init", "--quiet")
    return folder


@pytest.fixture
def rules(project: Path) -> Path:
    return project / ".claude" / "rules"


def test_list_says_when_each_rule_would_load_in_this_project(project: Path) -> None:
    listing = run_script(project, "list")

    assert "loads in every session" in find_entry(listing, "blank-lines")
    assert "loads for 3 files: backend 2, frontend 1" in find_entry(listing, "services")
    assert "loads for no file of this project" in find_entry(listing, "naming-python")
    assert "adds to naming" in find_entry(listing, "naming-js")
    assert all(f"\n{group}\n" in listing for group in ("common", "js", "python"))


def test_list_works_from_a_subfolder_and_without_git(project: Path, tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    write_files(plain, {"app/main.py": "", "node_modules/lib/index.js": "", ".venv/lib/site.py": ""})

    assert f"Project: {project}\n" in run_script(project / "backend", "list")
    listing = run_script(plain, "list")
    assert "loads for 1 file: app 1" in find_entry(listing, "naming-python")
    assert "loads for no file" in find_entry(listing, "naming-js")


def test_list_compares_the_copies_and_names_the_projects_own_rules(project: Path, rules: Path) -> None:
    write_files(rules, {
        "naming.md": read_rule("naming"), "comments.md": "# Comments are welcome\n",
        "services.md": OWN_PATHS + read_body("services"), "no-todo.md": "# No TODO in code\n",
    })

    listing = run_script(project, "list")

    assert find_entry(listing, "naming").split()[1] == "same"
    assert find_entry(listing, "comments").split()[1] == "differs"
    assert find_entry(listing, "blank-lines").split()[1] == "new"
    assert find_entry(listing, "services").split()[1] == "same"
    assert "loads for 2 files: backend 2" in find_entry(listing, "services")
    assert "no-todo.md: No TODO in code" in listing.split("Other rules of the project")[1]


def test_copy_takes_rules_and_groups(project: Path, rules: Path) -> None:
    run_script(project, "copy", "common", "naming-js.md")

    names = {path.name for path in rules.iterdir()}
    assert names == {path.name for path in (ROOT / "rules" / "common").iterdir()} | {"naming-js.md"}
    for name in ("naming-js", "services"):
        assert (rules / f"{name}.md").read_text(encoding="utf-8") == read_rule(name)


def test_copy_never_overwrites(project: Path, rules: Path) -> None:
    write_files(rules, {"comments.md": "# Comments are welcome\n"})

    output = run_script(project, "copy", "comments", "naming")

    assert (rules / "comments.md").read_text(encoding="utf-8") == "# Comments are welcome\n"
    assert "comments: left alone" in output and "naming: copied" in output


def test_copy_of_a_language_rule_says_what_it_adds_to(project: Path) -> None:
    assert "naming-js adds to naming" in run_script(project, "copy", "naming-js")
    assert "adds to" not in run_script(project, "copy", "naming", "naming-js")


def test_show_prints_the_text_of_the_plugin(project: Path, rules: Path) -> None:
    write_files(rules, {"comments.md": "# Comments are welcome\n"})

    assert run_script(project, "show", "comments").strip() == read_rule("comments").strip()


def test_diff_shows_exactly_what_replace_does(project: Path, rules: Path) -> None:
    write_files(rules, {"services.md": OWN_PATHS + "# One service per module\n"})

    diff = run_script(project, "diff", "services")
    output = run_script(project, "replace", "services")

    assert "-# One service per module" in diff and "+# One service per use case" in diff
    assert not re.search(r"^[-+](?:paths|  - )", diff, re.MULTILINE)
    assert "services: replaced" in output
    assert (rules / "services.md").read_text(encoding="utf-8") == OWN_PATHS + read_body("services")


def test_replace_leaves_missing_and_equal_rules_alone(project: Path, rules: Path) -> None:
    write_files(rules, {"naming.md": read_rule("naming")})

    output = run_script(project, "replace", "naming", "comments")

    assert "naming: already the same" in output and "comments: not in the project, use copy" in output
    assert not (rules / "comments.md").exists()


def test_a_copy_in_a_subfolder_is_found_and_updated_there(project: Path, rules: Path) -> None:
    write_files(rules, {"shared/naming.md": "# Old naming\n"})

    run_script(project, "replace", "naming")

    assert (rules / "shared" / "naming.md").read_text(encoding="utf-8") == read_rule("naming")
    assert not (rules / "naming.md").exists()


def test_nothing_is_written_through_a_link_out_of_the_project(project: Path, rules: Path, tmp_path: Path) -> None:
    write_files(tmp_path / "shared", {"naming.md": "# Shared naming\n"})
    rules.parent.mkdir()
    rules.symlink_to(tmp_path / "shared")

    assert "outside the project" in run_script(project, "replace", "naming", code=1)
    assert "outside the project" in run_script(project, "copy", "comments", code=1)
    assert [path.name for path in (tmp_path / "shared").iterdir()] == ["naming.md"]
    assert (tmp_path / "shared" / "naming.md").read_text(encoding="utf-8") == "# Shared naming\n"


def test_unknown_name_stops_before_anything_is_copied(project: Path, rules: Path) -> None:
    output = run_script(project, "copy", "naming", "golang", code=1)

    assert "golang" in output and "naming-python" in output
    assert not rules.exists()


@pytest.mark.parametrize(("front", "expected"), [
    ('paths: ["backend/**/*.ts"]', "backend 3"), ("paths: backend/**/repository.ts", "backend 1"),
    ("paths:\n  - backend/src/*/service.ts\n  - 'frontend/**'", "backend 1, frontend 1"),
    ("paths:\n  - 'backend/**/{repository,missing}.ts'", "backend 1"),
    ('paths: "backend/**/*.ts, frontend/**/*.ts"', "backend 3, frontend 1"),
    ("paths: [backend/**/*.ts, frontend/**/*.{js,ts}]", "backend 3, frontend 1"),
    ('paths:\n  - "backend/**/*.ts" # the server', "backend 3"), ('paths:\n\n  - "backend/**/*.ts"', "backend 3"),
    ('paths:\n  - "missing/**, backend/**"', "backend 3"),
])
def test_paths_of_a_copy_are_read_in_any_spelling(project: Path, rules: Path, front: str, expected: str) -> None:
    write_files(rules, {"services.md": f"---\n{front}\n---\n{read_body('services')}"})

    entry = find_entry(run_script(project, "list"), "services")

    assert re.search(rf"loads for \d files?: {expected}$", entry, re.MULTILINE)


# What Claude Code 2.1.358 does when it reads src/orders/orderService.ts, recorded with an InstructionsLoaded hook.
@pytest.mark.parametrize(("pattern", "is_loaded"), [
    ("**/*service*.{js,ts,py}", True), ("**/*[Ss]ervice*.ts", True), ("orderservice.ts", True), ("SRC/**", True),
    ("*.ts", True), ("*Service.ts", True), ("/src/**/*.ts", True), ("src/**/orderService.ts", True),
    ("src", True), ("/src", True), ("src/orders", True), ("orders/", True), ("src/orders/", True), ("orders/**", True),
    ("**/orders", True), ("src/*", True), ("{src,lib}/orders", True), ("src/{orders,{a,b}}/*.ts", True),
    ("src/[no]*/*.ts", True), ("src/order?/*.ts", True),
    ("/orders", False), ("orders/*.ts", False), ("src/*.ts", False), ("orderService.ts/", False), ("rc/**", False),
    ("./src/**", False), ("src [2024/**", False),
])
def test_patterns_match_as_in_claude_code(tmp_path: Path, pattern: str, is_loaded: bool) -> None:
    front = f"---\npaths:\n  - '{pattern}'\n---\n"
    rule = front + read_body("services")
    write_files(tmp_path, {"src/orders/orderService.ts": "", ".claude/rules/services.md": rule})

    entry = find_entry(run_script(tmp_path, "list"), "services")

    assert ("loads for 1 file: src 1" if is_loaded else "loads for no file of this project") in entry


def test_pattern_for_everything_loads_in_every_session(project: Path, rules: Path) -> None:
    write_files(rules, {"services.md": f'---\npaths: "**"\n---\n{read_body("services")}'})

    assert "loads in every session" in find_entry(run_script(project, "list"), "services")


def test_backend_rules_fit_names_in_camel_case(tmp_path: Path) -> None:
    write_files(tmp_path, {"src/orders/orderService.ts": "", "src/orders/OrderRepository.ts": ""})

    listing = run_script(tmp_path, "list")

    assert "loads for 1 file: src 1" in find_entry(listing, "services")
    assert "loads for 2 files: src 2" in find_entry(listing, "repositories")


@pytest.mark.parametrize(("before", "after"), [("\ufeff", ""), ("", " "), ("", "\t")])
def test_replace_keeps_paths_when_the_dashes_differ(project: Path, rules: Path, before: str, after: str) -> None:
    write_files(rules, {"services.md": f'{before}---\npaths: ["backend/**"]\n---{after}\n# Our services\n'})

    run_script(project, "replace", "services")

    text = (rules / "services.md").read_text(encoding="utf-8")
    assert text == f'---\npaths: ["backend/**"]\n---{after}\n' + read_body("services")


def test_a_file_without_paths_gets_those_of_the_plugin(project: Path, rules: Path) -> None:
    write_files(rules, {"services.md": "# Our services\n"})

    diff = run_script(project, "diff", "services")
    run_script(project, "replace", "services")

    assert "\n+paths:\n" in diff
    assert (rules / "services.md").read_text(encoding="utf-8") == read_rule("services")


def test_a_rule_in_several_places_is_shown_in_full_and_left_alone(project: Path, rules: Path) -> None:
    write_files(rules, {"backend/naming.md": "# Names of the server\n", "frontend/naming.md": read_rule("naming")})

    listing = run_script(project, "list")
    diff = run_script(project, "diff", "naming")
    output = run_script(project, "replace", "naming")

    assert re.search(r"naming +differs .*\n.*\n +lies in \.claude/rules/backend/naming\.md", listing)
    assert re.search(r"naming +same .*\n.*\n +lies in \.claude/rules/frontend/naming\.md", listing)
    assert "-# Names of the server" in diff
    assert "naming: left alone" in output and "backend/naming.md" in output and "frontend/naming.md" in output
    assert (rules / "backend" / "naming.md").read_text(encoding="utf-8") == "# Names of the server\n"


def test_rules_of_inner_folders_are_shown_and_the_copy_names_its_full_path(project: Path, rules: Path) -> None:
    write_files(project, {"packages/web/.claude/rules/naming.md": "# Names of the web\n"})

    listing = run_script(project / "packages" / "web", "list")
    output = run_script(project / "packages" / "web", "copy", "naming")

    assert "packages/web/.claude/rules/naming.md" in listing.split("Rules of folders inside the project")[1]
    assert f"naming: copied to {rules / 'naming.md'}\n" in output


def test_rules_behind_a_link_are_found_and_loops_end(project: Path, rules: Path) -> None:
    write_files(project, {"docs/rules/naming.md": "# Shared names\n", "docs/rules/ours.md": "# Our rule\n"})
    rules.mkdir(parents=True)
    (rules / "shared").symlink_to(project / "docs" / "rules")
    (project / "docs" / "rules" / "loop").symlink_to(rules)

    listing = run_script(project, "list")
    output = run_script(project, "copy", "naming", "naming-js")

    assert find_entry(listing, "naming").split()[1] == "differs"
    assert listing.count("ours.md: Our rule") == 1
    assert "naming: left alone" in output and "adds to" not in output
    assert not (rules / "naming.md").exists()


def test_files_of_submodules_count(project: Path, tmp_path: Path) -> None:
    write_files(tmp_path / "server", {"main.py": ""})
    run_git(tmp_path / "server", "init", "--quiet")
    commit_all(tmp_path / "server", "Start")
    submodule = ("submodule", "--quiet", "add", str(tmp_path / "server"), "server")
    run_git(project, "-c", "protocol.file.allow=always", *submodule)
    write_files(project, {"tools/new.py": ""})

    assert "loads for 2 files: server 1, tools 1" in find_entry(run_script(project, "list"), "naming-python")


def test_a_project_inside_a_home_folder_under_git_is_a_project(tmp_path: Path) -> None:
    write_files(tmp_path, {".gitignore": "*\n", "shop/app/main.py": ""})
    run_git(tmp_path, "init", "--quiet")

    listing = run_script(tmp_path / "shop", "list", HOME=str(tmp_path))

    assert f"Project: {tmp_path / 'shop'}\n" in listing
    assert "loads for 1 file: app 1" in find_entry(listing, "naming-python")


def test_nothing_is_copied_into_the_home_folder_also_through_a_link(tmp_path: Path) -> None:
    (tmp_path / "var" / "me").mkdir(parents=True)
    (tmp_path / "home").symlink_to(tmp_path / "var")

    output = run_script(tmp_path / "var" / "me", "copy", "naming", code=1, HOME=str(tmp_path / "home" / "me"))

    assert "This is your home folder" in output and not (tmp_path / "var" / "me" / ".claude").exists()


def test_rules_go_to_the_root_when_git_refuses_the_folder(project: Path, rules: Path) -> None:
    run_script(project / "backend", "copy", "naming", GIT_TEST_ASSUME_DIFFERENT_OWNER="1")

    assert (rules / "naming.md").is_file() and not (project / "backend" / ".claude").exists()


def test_an_old_encoding_does_not_stop_the_list(project: Path, rules: Path) -> None:
    write_files(rules, {"old.md": "# R\u00e8gle".encode("latin-1")})

    assert "old.md: R\ufffdgle" in run_script(project, "list")


def test_a_copy_in_an_old_encoding_is_named_before_anything_is_copied(project: Path, rules: Path) -> None:
    write_files(rules, {"naming.md": "# R\u00e8gle".encode("latin-1")})

    output = run_script(project, "copy", "comments", "naming", code=1)

    assert f"{rules / 'naming.md'} is not in UTF-8" in output and not (rules / "comments.md").exists()


@pytest.mark.skipif(sys.platform != "linux", reason="other systems do not allow such names")
def test_a_folder_name_in_an_old_encoding_does_not_stop_the_list(project: Path) -> None:
    folder = os.fsencode(project) + b"/caf\xe9"
    os.mkdir(folder)
    Path(os.fsdecode(folder), "main.py").touch()

    assert r"loads for 1 file: caf\udce9 1" in find_entry(run_script(project, "list"), "naming-python")


def test_skill_asks_before_it_writes_and_overwriting_needs_permission() -> None:
    _, front, body = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("---\n", 2)

    command = r"python3 -I \$\{CLAUDE_SKILL_DIR\}/scripts/install_rules\.py (\w+)"
    commands = set(re.findall(rf"^{command}", body, re.MULTILINE))

    assert re.search(r"^name: install-rules$", front, re.MULTILINE)
    assert re.search(r"^disable-model-invocation: true$", front, re.MULTILINE)
    assert commands == {"list", "show", "copy", "diff", "replace"}
    allowed = set(re.findall(rf"Bash\({command}(?: \*)?\)", front))
    assert allowed == {"list", "show", "copy", "diff"}
