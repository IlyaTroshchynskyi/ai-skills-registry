"""Names and sets of the assessment: criteria, answers, statuses, sizes and limits."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

REFERENCES = Path(__file__).resolve().parents[2] / "references"
RUBRICS = {
    "code": REFERENCES / "rubric-code.md",
    "infra": REFERENCES / "rubric-infra.md",
    "llm": REFERENCES / "rubric-llm.md",
}
SIGN_ROW = re.compile(r"^\| `([A-Z]{3})-([SANM])(\d)` \|", re.MULTILINE)
INFRA_ID = "infrastructure"
BUGS_ID = "bugs"
BUGS_PREFIX = "BUG"
PROJECT_ID = "project"
SETUP = ("BLD", "IMG", "DEP", "DOC")
ALWAYS = (*SETUP, "SCR", "PIP")
SETUP_LEADS = {"secret", "vulnerability", "licence"}
SETTINGS_FILE = re.compile(r"(^|/)[^/]*\.env(\.[^/]+)?$")
DOCKER_OR_PIPELINE = re.compile(
    r"(^|/)(Dockerfile[^/]*|[^/]+\.dockerfile|Containerfile|\.dockerignore|(docker-)?compose[^/]*\.ya?ml)$"
    r"|(^|/)(Jenkinsfile[^/]*|azure-pipelines[^/]*\.ya?ml|\.gitlab-ci\.yml|bitbucket-pipelines\.yml|\.travis\.yml"
    r"|cloudbuild\.ya?ml|dependabot\.ya?ml|renovate\.json5?)$|(^|/)(\.github/(workflows|actions)|\.circleci|\.buildkite)/.+",
    re.IGNORECASE,
)
DECIDING = ("ARC", "TST", "DEP", "EOL", "EVL")
DATED = {"DEP", "EOL", "LLM"}
EVALUATION = "EVL"
ANSWERS = {"yes", "no", "cannot tell", "n/a"}
SEVERITIES = ("critical", "high", "medium", "low")
CONFIDENCES = ("high", "medium", "low")
TIMES = {"now", "before launch", "cheaper now", "can wait"}
REVIEWS = {"confirmed": "confirmed", "rejected": "rejected", "insufficient data": "unproven"}
QUOTED = "quote checked"
HOLDS = {"confirmed", QUOTED}
KINDS = {"tech debt/maintenance", "threat"}
EDITS = {"lines", "structure"}
BREAKS = {"contract", "data"}
GUARDS = {"yes", "partly", "no"}
SIZES = ("spot", "several places", "refactoring")
MODEL_SIGNAL = "language model"
RISKS = {"entry point", "routes", "access", "money", "database", "external call", MODEL_SIGNAL}
CAUSES = {"R1", "R2", "R3", "R4", "R5"}
BLOCKERS = {"B1", "B2", "B3", "B4", "B5", "B6"}
SECRET_SIGNS = {"SEC-M2", "SEC-N4", "SEC-A3", "SCR-A1", "SCR-N1", "SCR-N2", "SCR-M1", "SCR-S1"}
TOP_SIGNS = {
    "CHG-M1",
    "BLD-M1",
    "SEC-M1",
    "SEC-M2",
    "SCR-M1",
    "NET-M1",
    "BAK-M1",
    "CMP-M1",
    "PIP-N2",
    "AGT-M1",
    "RAG-N1",
}
MASKED = "[masked]"
FINDING_FIELDS = (
    "id",
    "component",
    "criterion",
    "signs",
    "kind",
    "claim",
    "impact",
    "fix",
    "evidence",
    "severity",
    "confidence",
    "how_verified",
    "change",
)
NOT_FOR_BUGS = {"criterion", "signs", "kind"}
LEVELS = {"M": "Missing", "N": "Needs Improvement", "S": "Strong", "A": "Adequate"}
NO_DATA, NOT_FOUND, NOT_APPLICABLE = "insufficient data", "not found in this repository", "not applicable"
NOT_RUN = "the build and the tests pass"
CHECKS = {"build": "the build passes", "tests": "the tests pass"}
LARGEST = 15
FIRST_PAGE_BYTES = 80_000
ORDINARY_NAME = re.compile(r"(?![0-9a-f]{8}-[0-9a-f]{4}-)[a-z0-9]+([-_./:@][a-z0-9]+)+")
Json = dict[str, Any]
