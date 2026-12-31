"""Turn the plan into tasks, check what the agents wrote, and derive levels and verdicts by rule.

    assessment.py prepare      --out <folder>                    plan.json -> tasks/<component>.json
    assessment.py check        --out <folder> [--session ID]     agents/*.json: format, quotes, coverage
    assessment.py bug-task     --out <folder>                    -> tasks/bugs.json, only with --bugs
    assessment.py review-task  --out <folder>                    -> tasks/review.json, one for everything
    assessment.py grade        --out <folder> [--session ID]     -> assessment.json
    assessment.py charts       --out <folder>                    assessment.json -> charts/*.svg
    assessment.py check-report --out <folder>                    report.md against assessment.json

The rules are those of references/verdict-rules.md. The signs are read from the rubrics, so the rubrics stay
the only copy.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

# `python3 -I` leaves the folder of this script out of sys.path. Only this folder of the plugin goes back in:
# never the assessed repository or the working folder. No bytecode is written into the plugin.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from assess.charts import draw_charts  # noqa: E402
from assess.checking import check  # noqa: E402
from assess.grading import grade  # noqa: E402
from assess.prepare import prepare  # noqa: E402
from assess.report import check_report, short  # noqa: E402
from assess.review import bug_task, review_task  # noqa: E402


ACTIONS = ("prepare", "check", "bug-task", "review-task", "grade", "charts", "check-report")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=ACTIONS)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--session", help="session ID, to count the files the agents really opened")
    options = parser.parse_args()
    out = options.out.expanduser().resolve()
    if options.action == "prepare":
        answer: Any = prepare(out)
    elif options.action == "check":
        answer = check(out, options.session)
    elif options.action == "bug-task":
        answer = bug_task(out)
    elif options.action == "review-task":
        answer = review_task(out)
    elif options.action == "grade":
        answer = short(grade(out, options.session))
    elif options.action == "charts":
        answer = draw_charts(out)
    else:
        answer = check_report(out)
    print(json.dumps(answer, indent=1, ensure_ascii=False))
    if options.action == "check":
        wrong = lambda part: part["errors"] or part.get("not_opened") or part.get("opened_in_part")
        return 1 if any(wrong(part) for part in answer["parts"].values()) else 0
    if options.action == "check-report":
        return 1 if any(answer.values()) else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
