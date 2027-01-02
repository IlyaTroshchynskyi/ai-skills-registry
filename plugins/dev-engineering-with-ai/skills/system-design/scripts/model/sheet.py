"""The calculation sheet of design.json: every value is a number with a source or a formula over other values."""

from __future__ import annotations

import ast
import math
import operator
from dataclasses import dataclass, field
from typing import Any

OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
             ast.Pow: operator.pow}
SIGNS = {ast.Add: "+", ast.Sub: "−", ast.Mult: "×", ast.Div: "÷", ast.Pow: "^"}
FUNCTIONS = {"min": min, "max": max, "ceil": math.ceil, "floor": math.floor, "round": round, "sqrt": math.sqrt,
             "log": math.log}
PRICE_FUNCTION = "cost"
MAX_POWER = 100
ASSUMPTION = "assumption"
CHOICE = "choice"
SENSITIVITY_STEP = 1.2
FELT_EFFECT = 0.005
GOAL_FACTORS = (1.2, 1 / 1.2, 1.5, 1 / 1.5, 2, 1 / 2, 3, 1 / 3, 5, 1 / 5, 10, 1 / 10)


class FormulaError(Exception):
    pass


@dataclass
class Sheet:
    results: dict[str, float] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def price_amount(amount: float, price: dict[str, Any]) -> float:
    """Sum a tiered price: each tier is [upper limit of the amount or null, price of one unit]."""
    total = 0.0
    lower = 0.0
    for upper, unit_price in price["tiers"]:
        top = math.inf if upper is None else upper
        total += max(0.0, min(amount, top) - lower) * unit_price
        lower = top
    return total


def parse_formula(text: str) -> ast.expr:
    try:
        return ast.parse(text, mode="eval").body
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        raise FormulaError("is not a formula") from None


def split_price_call(node: ast.Call) -> tuple[ast.expr, str]:
    if len(node.args) != 2 or not isinstance(node.args[1], ast.Name):
        raise FormulaError("cost needs an amount and the name of a price: cost(traffic_gb, cdn_traffic)")
    return node.args[0], node.args[1].id


def list_names(node: ast.expr) -> set[str]:
    """Names of the values in a formula, without functions and prices."""
    if isinstance(node, ast.Name):
        return {node.id}
    if isinstance(node, ast.Call):
        is_price = isinstance(node.func, ast.Name) and node.func.id == PRICE_FUNCTION
        arguments = [split_price_call(node)[0]] if is_price else node.args
        return set().union(*(list_names(argument) for argument in arguments))
    return set().union(*(list_names(child) for child in ast.iter_child_nodes(node) if isinstance(child, ast.expr)))


def list_price_names(node: ast.expr) -> set[str]:
    return {split_price_call(child)[1] for child in ast.walk(node) if isinstance(child, ast.Call)
            and isinstance(child.func, ast.Name) and child.func.id == PRICE_FUNCTION}


def list_numbers(node: ast.expr) -> set[float]:
    """Numbers written inside a formula."""
    return {child.value for child in ast.walk(node) if isinstance(child, ast.Constant)}


def raise_to_power(base: float, power: float) -> float:
    if abs(power) > MAX_POWER:
        raise FormulaError(f"a power above {MAX_POWER} is not allowed")
    return float(base) ** power


def compute_node(node: ast.expr, values: dict[str, float], prices: dict[str, Any]) -> float:
    if isinstance(node, ast.Constant) and is_number(node.value):
        return node.value
    if isinstance(node, ast.Name):
        return values[node.id]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -compute_node(node.operand, values, prices)
    if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
        left, right = compute_node(node.left, values, prices), compute_node(node.right, values, prices)
        return raise_to_power(left, right) if isinstance(node.op, ast.Pow) else OPERATORS[type(node.op)](left, right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
        if node.func.id == PRICE_FUNCTION:
            amount, price_name = split_price_call(node)
            if price_name not in prices:
                raise FormulaError(f"there is no price {price_name}")
            return price_amount(compute_node(amount, values, prices), prices[price_name])
        if node.func.id in FUNCTIONS:
            return FUNCTIONS[node.func.id](*(compute_node(argument, values, prices) for argument in node.args))
    raise FormulaError("only numbers, names, + - * / **, brackets and "
                       f"{', '.join([*FUNCTIONS, PRICE_FUNCTION])} are allowed")


def evaluate_formula(text: str, values: dict[str, float], prices: dict[str, Any]) -> float:
    try:
        result = compute_node(parse_formula(text), values, prices)
    except ZeroDivisionError:
        raise FormulaError("divides by zero") from None
    except (OverflowError, ValueError, TypeError) as error:
        raise FormulaError(f"cannot be computed: {error}") from None
    if not is_number(result):
        raise FormulaError("gives no ordinary number")
    return result


def read_dependencies(values: dict[str, Any], sheet: Sheet) -> dict[str, set[str]]:
    dependencies: dict[str, set[str]] = {}
    for name, entry in values.items():
        if "formula" not in entry:
            continue
        try:
            needed = list_names(parse_formula(entry["formula"]))
        except FormulaError as error:
            sheet.problems.append(f"{name}: {error}.")
            continue
        unknown = sorted(needed - values.keys())
        if unknown:
            sheet.problems.append(f"{name}: there is no value {', '.join(unknown)}.")
        else:
            dependencies[name] = needed
    return dependencies


def evaluate_sheet(design: dict[str, Any], changed: dict[str, float] | None = None) -> Sheet:
    """Compute every value whose inputs are known. `changed` replaces constants for a what-if run."""
    sheet = Sheet()
    values, prices = design.get("values", {}), design.get("prices", {})
    waiting = read_dependencies(values, sheet)
    for name, entry in values.items():
        if "formula" in entry:
            continue
        if entry.get("value") is None:
            sheet.missing.append(name)
        elif not is_number(entry["value"]):
            sheet.problems.append(f"{name}: value has to be a number.")
        else:
            sheet.results[name] = (changed or {}).get(name, entry["value"])
    while ready := [name for name, needed in waiting.items() if needed <= sheet.results.keys()]:
        for name in ready:
            del waiting[name]
            try:
                sheet.results[name] = evaluate_formula(values[name]["formula"], sheet.results, prices)
            except FormulaError as error:
                sheet.problems.append(f"{name}: {error}.")
    circles = [name for name in waiting if reaches_itself(name, waiting)]
    if circles:
        sheet.problems.append(f"These values need each other: {', '.join(circles)}.")
    return sheet


def reaches_itself(start: str, dependencies: dict[str, set[str]]) -> bool:
    seen: set[str] = set()
    queue = list(dependencies[start])
    while queue:
        name = queue.pop()
        if name == start:
            return True
        if name not in seen:
            seen.add(name)
            queue += dependencies.get(name, ())
    return False


def is_share(entry: dict[str, Any], number: float) -> bool:
    """A part of a whole, which cannot grow above it. A growth of 150% is no share."""
    return entry.get("unit") == "%" and number <= 1


def find_broken_goal(design: dict[str, Any], results: dict[str, float], name: str) -> tuple[float, str] | None:
    """The smallest error of an assumption that breaks a goal which is met now: the factor and the goal."""
    met = {goal["label"] for goal in check_goals(design, results) if goal["is_met"]}
    is_limited = is_share(design["values"][name], results[name])
    for factor in GOAL_FACTORS:
        value = results[name] * factor
        if is_limited and value > 1:
            continue
        for goal in check_goals(design, evaluate_sheet(design, {name: value}).results):
            if goal["label"] in met and goal["is_met"] is False:
                return factor, goal["label"]
    return None


def rank_assumptions(design: dict[str, Any], results: dict[str, float]) -> list[dict[str, Any]]:
    """Assumptions that break a goal first, the smallest error on top, then by their effect on the key values."""
    values = design.get("values", {})
    key_names = [name for name in design.get("key_values", []) if results.get(name)]
    ranking = []
    for name, entry in values.items():
        if entry.get("source") != ASSUMPTION or name not in results:
            continue
        is_higher = not is_share(entry, results[name]) or results[name] * SENSITIVITY_STEP <= 1
        tried = results[name] * SENSITIVITY_STEP if is_higher else results[name] / SENSITIVITY_STEP
        changed = evaluate_sheet(design, {name: tried}).results
        effects = {key: changed[key] / results[key] - 1 for key in key_names if key in changed and key != name}
        felt = {key: effect for key, effect in effects.items() if abs(effect) >= FELT_EFFECT}
        ranking.append({"name": name, "tried": tried, "is_higher": is_higher,
                        "effects": dict(sorted(felt.items(), key=lambda item: -abs(item[1]))),
                        "breaks": find_broken_goal(design, results, name)})
    return sorted(ranking, key=rank)


def rank(row: dict[str, Any]) -> tuple[float, float]:
    error = abs(math.log(row["breaks"][0])) if row["breaks"] else math.inf
    return error, -sum(map(abs, row["effects"].values()))


def check_goals(design: dict[str, Any], results: dict[str, float]) -> list[dict[str, Any]]:
    """Each goal compares what the design gives with what was promised. Without `actual` a test will prove it."""
    rows = []
    for goal in design.get("goals", []):
        actual, limit = results.get(goal.get("actual")), results.get(goal["limit"])
        is_met = None
        if actual is not None and limit is not None:
            is_met = actual <= limit if goal["rule"] == "at most" else actual >= limit
        rows.append({**goal, "is_met": is_met})
    return rows
