"""What build_page.py refuses and what it puts on the page."""
import json
import re
from collections.abc import Callable

import pytest
from helpers import PROJECT_URL, SECRET, TASK, Workspace, build_code_map, read_page_data


def find_node(page: dict, node_id: str) -> dict:
    return next(node for node in page["nodes"] if node["id"] == node_id)


def test_page_holds_every_file_and_numbers_from_git(workspace: Workspace) -> None:
    folder = workspace.collect()

    finished = workspace.build(folder, build_code_map())
    page = read_page_data(folder)

    assert finished.returncode == 0, finished.stderr
    assert f"Page: file://{folder}/index.html" in finished.stdout
    assert page["subject"] == {"kind": "mergeRequest", "name": "!7"}
    assert page["title"] == "one letter for `one` refund with `**options`"
    assert (page["summary"]["project"], page["summary"]["fileCount"]) == ("orders", 10)
    assert (find_node(page, "service")["added"], find_node(page, "service")["deleted"]) == (1, 0)
    assert find_node(page, "big")["files"][0]["hiddenLines"] == 101
    assert [layer["name"] for layer in page["layers"]] == ["Entry", "Refunds", "Other"]


def test_links_lead_to_the_file_in_the_right_commit(workspace: Workspace) -> None:
    folder = workspace.collect()
    workspace.build(folder, build_code_map())

    page = read_page_data(folder)
    urls = {file["path"]: file["url"] for node in page["nodes"] for file in node["files"]}

    assert urls["src/service.ts"] == f"{PROJECT_URL}/-/blob/{workspace.head}/src/service.ts"
    assert urls["docs/gone.md"] == f"{PROJECT_URL}/-/blob/{workspace.base}/docs/gone.md"
    assert urls["app/[id]/page.tsx"].endswith("/app/%5Bid%5D/page.tsx")
    assert page["taskCheck"]["mismatches"][0]["url"].endswith(f"{workspace.head}/src/service.ts#L2")
    assert [(link["kind"], link["name"]) for link in page["links"]] == [("mergeRequest", "!7"), ("task", f"#{TASK}")]


def test_unchanged_neighbour_is_marked_and_shows_its_real_lines(workspace: Workspace) -> None:
    folder = workspace.collect()
    workspace.build(folder, build_code_map())

    routes = find_node(read_page_data(folder), "routes")

    assert routes["isUnchanged"] and routes["files"][0]["status"] == "unchanged"
    assert routes["excerpt"] == {
        "from": 2, "to": 3, "text": "route 2\nroute 3", "marks": [[6, 1, 2], [6, 1, 2]]}


def test_code_of_the_diff_is_marked_by_the_whole_file(workspace: Workspace) -> None:
    folder = workspace.collect()
    workspace.build(folder, build_code_map())

    page = read_page_data(folder)
    file = find_node(page, "service")["files"][0]
    marked = [(line[1:][start:start + size], page["markKinds"][kind])
              for line, marks in zip(file["diff"].split("\n"), file["marks"], strict=True)
              for start, size, kind in zip(*[iter(marks)] * 3, strict=True)]

    assert marked == [
        ("export", "keyword"), ("function", "keyword"), ("refund", "function"), ("if", "keyword"),
        ("return", "keyword"), ("sendLetter", "function"), ('"📨📨"', "string"), ("true", "constant")]


def test_step_lights_all_its_files_and_links_between_them(workspace: Workspace) -> None:
    folder = workspace.collect()
    workspace.build(folder, build_code_map())

    first, second, *_ = read_page_data(folder)["walkthrough"]

    assert (first["activeNodes"], first["activeEdges"]) == (["service", "routes"], ["edge-1"])
    assert second["activeEdges"] == []


def test_code_cannot_break_out_of_the_page(workspace: Workspace) -> None:
    folder = workspace.collect()
    workspace.build(folder, build_code_map())

    text = (folder / "index.html").read_text()

    assert text.count("</script>") == 2
    assert "const row0 = '</script><b>$& $1';" in find_node(read_page_data(folder), "big")["files"][0]["diff"]
    assert SECRET not in text


def test_page_makes_no_network_requests_and_has_no_sound(workspace: Workspace) -> None:
    folder = workspace.collect()
    workspace.build(folder, build_code_map())

    markup = re.sub(r'(?s)<script type="application/json".*?</script>', "", (folder / "index.html").read_text())

    assert "default-src 'none'" in markup
    assert not re.findall(r'(?:src|href)="(?!data:|\$\{)[^"]+"', markup)
    assert not re.search(r"@import|fetch\(|XMLHttpRequest|speechSynthesis|new Audio|fonts\.googleapis", markup)
    assert '<html lang="en">' in markup


def drop_file(code_map: dict) -> None:
    code_map["layers"][2]["blocks"][1]["paths"].remove("package-lock.json")


def repeat_file(code_map: dict) -> None:
    code_map["layers"][2]["blocks"][1]["paths"].append("src/service.ts")


def add_unknown_file(code_map: dict) -> None:
    code_map["layers"][0]["blocks"][0]["path"] = "src/no-such-file.ts"


def add_unchanged_to_group(code_map: dict) -> None:
    code_map["layers"][2]["blocks"][1]["paths"].append("src/routes.ts")


def unlink_neighbour(code_map: dict) -> None:
    code_map["edges"] = [edge for edge in code_map["edges"] if "routes" not in edge.values()]


def break_edge(code_map: dict) -> None:
    code_map["edges"][0]["to"] = "nowhere"


def draw_an_answer(code_map: dict) -> None:
    code_map["edges"].append({"from": "service", "to": "routes", "label": "answer", "detail": "Tells the result."})


def break_step(code_map: dict) -> None:
    code_map["steps"][1]["blocks"] = ["nowhere"]


def empty_step_text(code_map: dict) -> None:
    code_map["steps"][1]["text"] = " "


def add_many_steps(code_map: dict) -> None:
    code_map["steps"] *= 3


def add_many_blocks(code_map: dict) -> None:
    blocks = code_map["layers"][0]["blocks"]
    blocks.extend({**blocks[0], "id": f"copy-{number}"} for number in range(14))


def add_many_layers(code_map: dict) -> None:
    code_map["layers"] *= 3


def drop_role(code_map: dict) -> None:
    del code_map["layers"][1]["blocks"][0]["role"]


def repeat_id(code_map: dict) -> None:
    code_map["layers"][1]["blocks"][1]["id"] = "service"


def drop_mismatches(code_map: dict) -> None:
    del code_map["mismatches"]


def move_mismatch_past_the_end(code_map: dict) -> None:
    code_map["mismatches"][0]["line"] = 500


def ask_for_lines_past_the_end(code_map: dict) -> None:
    code_map["layers"][0]["blocks"][0]["lines"] = "79-90"


@pytest.mark.parametrize(("spoil", "message"), [
    (drop_file, "A file of the diff is not on the graph: package-lock.json"),
    (repeat_file, "src/service.ts stands in several blocks: service, rest"),
    (add_unknown_file, "src/no-such-file.ts is neither in the diff nor in commit"),
    (add_unchanged_to_group, "src/routes.ts is not in the diff"),
    (unlink_neighbour, 'Block "routes": the file did not change and nothing links to it.'),
    (break_edge, 'Edge routes -> nowhere: there is no block "nowhere".'),
    (draw_an_answer, "Edge service -> routes: another edge links the same two blocks"),
    (break_step, 'Step 2: there is no block "nowhere".'),
    (empty_step_text, "Step 2: text is missing."),
    (add_many_steps, "12 steps, and there should be 8 at most."),
    (add_many_blocks, "19 blocks, and the page holds 18"),
    (add_many_layers, "9 layers, and the page holds 6"),
    (drop_role, 'Block "service" (layer "Refunds"): role is missing.'),
    (repeat_id, 'The id "service" belongs to several blocks.'),
    (drop_mismatches, "mismatches is missing"),
    (move_mismatch_past_the_end, "there is no line 500"),
    (ask_for_lines_past_the_end, "cannot take lines 79-90 of src/routes.ts"),
])
def test_wrong_map_stops_the_build(workspace: Workspace, spoil: Callable[[dict], None], message: str) -> None:
    folder = workspace.collect()
    code_map = build_code_map()
    spoil(code_map)

    finished = workspace.build(folder, code_map)

    assert finished.returncode == 1
    assert message in finished.stderr and "Traceback" not in finished.stderr
    assert not (folder / "index.html").exists()


@pytest.mark.parametrize("code_map", [
    [], {"layers": "none", "steps": []}, {"layers": [{"name": "A", "blocks": ["src/service.ts"]}], "steps": [{}]},
    {"layers": [{"blocks": [{"id": 5, "path": ["a"]}, {"paths": "src"}]}], "steps": ["one"], "edges": {}},
    {"title": "T", "layers": [
        {"name": "A", "blocks": [{"id": "a", "path": "src/service.ts", "sub": "s", "role": "r"}]}],
     "steps": [{"title": 1, "blocks": ["a"]}], "edges": [{"from": ["a"], "to": None}], "mismatches": [{"line": "2"}]},
])
def test_map_of_a_wrong_shape_is_explained_without_a_traceback(workspace: Workspace, code_map: object) -> None:
    folder = workspace.collect()

    finished = workspace.build(folder, code_map)

    assert finished.returncode == 1
    assert finished.stderr.startswith("The page was not built:\n") and "Traceback" not in finished.stderr


def test_broken_json_is_named(workspace: Workspace) -> None:
    folder = workspace.collect()
    (folder / "source" / "map.json").write_text("{,}")

    finished = workspace.run_script("build_page.py", str(folder))

    assert finished.returncode == 1
    assert "map.json is not JSON:" in finished.stderr


def test_block_missing_from_the_story_is_only_a_note(workspace: Workspace) -> None:
    folder = workspace.collect()
    code_map = build_code_map()
    code_map["steps"].pop(1)

    finished = workspace.build(folder, code_map)

    assert finished.returncode == 0
    assert "No step mentions: big." in finished.stdout


def test_files_with_one_name_get_their_folder_in_the_label(workspace: Workspace) -> None:
    folder = workspace.collect()
    code_map = build_code_map()
    group = code_map["layers"][2]["blocks"][1]
    for block_id, path in {"brackets": "app/[id]/page.tsx", "decoy": "app/i/page.tsx"}.items():
        group["paths"].remove(path)
        code_map["layers"][1]["blocks"].append({"id": block_id, "path": path, "sub": "Page", "role": "Page."})

    workspace.build(folder, code_map)
    labels = {node["id"]: node["label"] for node in read_page_data(folder)["nodes"]}

    assert (labels["brackets"], labels["decoy"], labels["service"]) == ("[id]/page.tsx", "i/page.tsx", "service.ts")


@pytest.mark.parametrize("sizes", [[1], [18], [4, 4, 4, 3, 3], [1, 2, 3, 4, 5, 3], [9, 9]])
def test_blocks_stay_apart_and_inside_the_canvas(workspace: Workspace, sizes: list[int]) -> None:
    folder = workspace.collect()
    changes_path = folder / "source" / "changes.json"
    changes = json.loads(changes_path.read_text())
    sample = changes["files"][0]
    paths = [f"src/module-{number}/a-rather-long-file-name.ts" for number in range(sum(sizes))]
    changes["files"] = [{**sample, "path": path, "status": "modified", "old_path": None} for path in paths]
    changes_path.write_text(json.dumps({**changes, "tasks": []}))
    numbers = iter(range(sum(sizes)))
    layers = [{"name": "Layer", "blocks": [
        {"id": f"block-{number}", "path": paths[number], "sub": "Subtitle", "role": "Role."}
        for _, number in zip(range(size), numbers, strict=False)]} for size in sizes]

    finished = workspace.build(folder, {"title": "Grid", "layers": layers, "steps": [
        {"title": "All", "text": "All.", "blocks": ["block-0"]}]})

    assert finished.returncode == 0, finished.stderr
    nodes = read_page_data(folder)["nodes"]
    assert len(nodes) == sum(sizes)
    assert all(node["x"] >= 194 and node["x"] + node["w"] <= 1178 for node in nodes)
    assert len({(node["x"], node["y"]) for node in nodes}) == len(nodes)
