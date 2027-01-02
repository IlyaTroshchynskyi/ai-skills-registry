"""Mermaid text of the C4 diagrams, built from the system that design.json describes."""

from __future__ import annotations

from typing import Any

from model.wording import get_words

STYLES = {
    "person": "fill:#08427b,color:#ffffff,stroke:#052e56",
    "part": "fill:#1168bd,color:#ffffff,stroke:#0b4884",
    "store": "fill:#2f6fa8,color:#ffffff,stroke:#1f4e79",
    "external": "fill:#6b6b6b,color:#ffffff,stroke:#4d4d4d",
}
SHAPES = {"store": ('[("', '")]'), "queue": ('(["', '"])')}
BOUNDARY_STYLE = "fill:none,stroke:#6b6b6b,stroke-width:2px,stroke-dasharray:6 4"
MAX_CONTEXT_LABELS = 3
SYSTEM_NODE = "the_system"
# Without the wide gaps labels of neighbouring lines cover each other and the blocks. Not for the deployment:
# draw.io puts nested places on top of each other with dagre.
WIDE_LAYOUT = """---
config:
  layout: dagre
  flowchart:
    nodeSpacing: 90
    rankSpacing: 110
---
"""


def escape(text: str) -> str:
    replacements = (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;"), ('"', "&quot;"), ("\n", " "))
    for character, replacement in replacements:
        text = text.replace(character, replacement)
    return text


def draw_node(node_id: str, name: str, details: list[str], kind: str = "service") -> str:
    opening, closing = SHAPES.get(kind, ('["', '"]'))
    lines = [f"<b>{escape(name)}</b>", *(escape(line) for line in details if line)]
    return f"{node_id}{opening}{'<br/>'.join(lines)}{closing}"


def draw_link(source: str, target: str, labels: list[str], is_background: bool = False) -> str:
    arrow = "-.->" if is_background else "-->"
    label = "<br/>".join(escape(label) for label in labels if label)
    return f'{source} {arrow}|"{label}"| {target}' if label else f"{source} {arrow} {target}"


def draw_styles(classes: dict[str, list[str]]) -> list[str]:
    lines = []
    for name, nodes in classes.items():
        if nodes:
            lines += [f"classDef {name} {STYLES[name]}", f"class {','.join(nodes)} {name}"]
    return lines


def assemble(lines: list[str], layout: str = "") -> str:
    return layout + "\n".join(["flowchart TB", *(f"  {line}" for line in lines)]) + "\n"


def draw_person(person: dict[str, Any], words: dict[str, str]) -> str:
    return draw_node(person["id"], person["name"], [f"[{words['person']}]", person.get("does", "")])


def draw_external(external: dict[str, Any], words: dict[str, str]) -> str:
    technology = ", ".join(filter(None, [words["external"], external.get("technology", "")]))
    return draw_node(external["id"], external["name"], [f"[{technology}]", external.get("does", "")])


def draw_context(design: dict[str, Any]) -> str:
    """People and other systems around ours, which is one block."""
    system, words = design["system"], get_words(design)
    part_ids = {part["id"] for part in system["parts"]}
    labels: dict[tuple[str, str], list[str]] = {}
    for link in system["links"]:
        source, target = (SYSTEM_NODE if end in part_ids else end for end in (link["from"], link["to"]))
        if source != target:
            known = labels.setdefault((source, target), [])
            known += [link["what"]] if link["what"] not in known else []
    lines = [draw_person(person, words) for person in system["people"]]
    lines.append(draw_node(SYSTEM_NODE, system["name"], [f"[{words['system']}]", system.get("does", "")]))
    lines += [draw_external(external, words) for external in system.get("external", [])]
    lines += [draw_link(*ends, known[:MAX_CONTEXT_LABELS] + ["…"] * (len(known) > MAX_CONTEXT_LABELS))
              for ends, known in labels.items()]
    classes = {"person": [person["id"] for person in system["people"]], "part": [SYSTEM_NODE],
               "external": [external["id"] for external in system.get("external", [])]}
    return assemble(lines + draw_styles(classes), WIDE_LAYOUT)


def draw_containers(design: dict[str, Any]) -> str:
    """What runs and what stores data inside our system, with the technology of each part."""
    system, words = design["system"], get_words(design)
    lines = [draw_person(person, words) for person in system["people"]]
    lines.append(f'subgraph {SYSTEM_NODE}["{escape(system["name"])} [{escape(words["system"])}]"]')
    lines += ["  " + draw_node(part["id"], part["name"], [f"[{part['technology']}]", part["does"]], part["kind"])
              for part in system["parts"]]
    lines += ["end", *(draw_external(external, words) for external in system.get("external", []))]
    lines += [draw_link(link["from"], link["to"], [link["what"], f"[{link['how']}]" if link.get("how") else ""],
                        link.get("background", False)) for link in system["links"]]
    lines.append(f"style {SYSTEM_NODE} {BOUNDARY_STYLE}")
    stores = [part["id"] for part in system["parts"] if part["kind"] != "service"]
    classes = {"person": [person["id"] for person in system["people"]],
               "part": [part["id"] for part in system["parts"] if part["id"] not in stores], "store": stores,
               "external": [external["id"] for external in system.get("external", [])]}
    return assemble(lines + draw_styles(classes), WIDE_LAYOUT)


def get_placed_id(placed: dict[str, Any]) -> str:
    return placed.get("id") or f"{placed['part']}_{placed['place']}"


def draw_place(place: dict[str, Any], deployment: dict[str, Any], parts: dict[str, Any]) -> list[str]:
    lines = [f'subgraph {place["id"]}["{escape(place["name"])}"]']
    for placed in deployment["placed"]:
        if placed["place"] == place["id"]:
            part = parts[placed["part"]]
            lines.append("  " + draw_node(get_placed_id(placed), part["name"],
                                          [f"[{part['technology']}]", placed.get("note", "")], part["kind"]))
    for inner in deployment["places"]:
        if inner.get("inside") == place["id"]:
            lines += [f"  {line}" for line in draw_place(inner, deployment, parts)]
    return [*lines, "end"]


def draw_deployment(design: dict[str, Any]) -> str:
    """Where each part runs: cloud, region, zone, and how many copies of it."""
    system, words = design["system"], get_words(design)
    deployment = system["deployment"]
    parts = {part["id"]: part for part in system["parts"]}
    linked = {end for link in deployment.get("links", []) for end in (link["from"], link["to"])}
    people = [person for person in system["people"] if person["id"] in linked]
    externals = [external for external in system.get("external", []) if external["id"] in linked]
    lines = [draw_person(person, words) for person in people]
    for place in deployment["places"]:
        if not place.get("inside"):
            lines += draw_place(place, deployment, parts)
    lines += [draw_external(external, words) for external in externals]
    lines += [draw_link(link["from"], link["to"], [link.get("what", "")], link.get("background", False))
              for link in deployment.get("links", [])]
    lines += [f"style {place['id']} {BOUNDARY_STYLE}" for place in deployment["places"]]
    classes: dict[str, list[str]] = {"person": [person["id"] for person in people], "part": [], "store": [],
                                     "external": [external["id"] for external in externals]}
    for placed in deployment["placed"]:
        is_service = parts[placed["part"]]["kind"] == "service"
        classes["part" if is_service else "store"].append(get_placed_id(placed))
    return assemble(lines + draw_styles(classes))


def draw_all(design: dict[str, Any]) -> dict[str, str]:
    diagrams = {"context": draw_context(design), "containers": draw_containers(design),
                "deployment": draw_deployment(design)}
    return diagrams | {extra["id"]: extra["mermaid"].rstrip() + "\n" for extra in design.get("extra_diagrams", [])}
