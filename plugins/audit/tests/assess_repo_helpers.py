"""What the tests of the assess-repo skill share."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import assess.parts
from assess.constants import RUBRICS

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "assess-repo"
AGENTS = ("code-assessor", "infra-assessor", "independent-reviewer", "bug-finder")
KEY = "Zq8" + "vT2mK9xW4bN7"


def answers(code: str, **changed: str) -> dict[str, dict[str, Any]]:
    good = {"S": "yes", "A": "yes", "N": "no", "M": "no"}
    place = {"note": "x", "evidence": ["app/main.py:1"]}
    own = next(found[code] for kind in RUBRICS if code in (found := assess.parts.rubric_signs(kind)))
    signs = {sign: {"answer": good[sign[4]], **place} for sign in own}
    for sign, answer in changed.items():
        signs[f"{code}-{sign}"] = {"answer": answer, "note": "x"}
    return signs


def run(script: str, *arguments: Any) -> tuple[int, Any]:
    done = subprocess.run(
        [sys.executable, "-I", "-B", str(SKILL / "scripts" / f"{script}.py"), *map(str, arguments)],
        capture_output=True,
        text=True,
    )
    assert done.stdout, done.stderr
    return done.returncode, json.loads(done.stdout)


def git(folder: Path, *words: str) -> str:
    who = ["-c", "user.name=a", "-c", "user.email=a@b.c"]
    return subprocess.run(["git", *who, *words], cwd=folder, check=True, capture_output=True, text=True).stdout


def commit(folder: Path) -> None:
    git(folder, "init", "-q")
    git(folder, "add", "-A")
    git(folder, "commit", "-qm", "x")


def finding(**changed: Any) -> dict[str, Any]:
    return {
        "id": "APP-1",
        "component": "app",
        "criterion": "ERR",
        "signs": ["ERR-N1"],
        "kind": "threat",
        "claim": "c",
        "impact": "i",
        "fix": "f",
        "evidence": [{"file": "app/main.py", "lines": "7-8", "quote": "except Exception:"}],
        "severity": "high",
        "confidence": "high",
        "how_verified": "read",
        "change": {"files": ["app/main.py:7-8"], "edit": "lines", "breaks": [], "tests": "no"},
        **changed,
    }


def planned(project: Path, tmp_path: Path, findings: list[dict[str, Any]], signs: dict[str, Any] | None = None) -> Path:
    out = tmp_path / "out"
    run("scan_repo", "inventory", project, "--out", out)
    plan = {
        "language": "English",
        "components": [{"id": "app", "prefix": "APP", "paths": ["app/"], "criteria": ["ERR"]}],
    }
    (out / "plan.json").write_text(json.dumps(plan))
    run("assessment", "prepare", "--out", out)
    (out / "agents").mkdir()
    result = {"signs": signs or answers("ERR", N1="yes"), "findings": findings, "files_read": ["app/main.py"]}
    (out / "agents" / "app.json").write_text(json.dumps(result))
    return out


def two_parts(project: Path, tmp_path: Path, findings: list[dict[str, Any]]) -> Path:
    out = planned(project, tmp_path, findings)
    plan = json.loads((out / "plan.json").read_text())
    plan["components"].append({"id": "names", "prefix": "NAM", "paths": ["app/names.py"], "criteria": ["ERR"]})
    (out / "plan.json").write_text(json.dumps(plan))
    run("assessment", "prepare", "--out", out)
    signs = answers("ERR", N1="yes")
    signs["ERR-N1"] |= {"owner": "app", "evidence": ["app/main.py:8"]}
    (out / "agents" / "names.json").write_text(
        json.dumps({"signs": signs, "findings": [], "files_read": ["app/names.py"]})
    )
    return out


def graded(out: Path, answer: str) -> dict[str, Any]:
    (out / "review").mkdir()
    (out / "review" / "review.json").write_text(json.dumps([{"id": "APP-1", "answer": answer, "reason": "r"}]))
    return run("assessment", "grade", "--out", out)[1]
