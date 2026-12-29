"""Names and files of the results folder, shared by all scripts."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

RESULTS_FOLDER = "repo-assessment-"
TEST_RUN_FOLDER = "test-run"
RUN_OUTPUT_FOLDER = "run-output"
COVERAGE_REPORTS = re.compile(
    r"^(coverage-summary\.json|lcov\.info|(cobertura[\w-]*|coverage)\.xml|jacoco[\w-]*\.xml)$", re.IGNORECASE
)


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
