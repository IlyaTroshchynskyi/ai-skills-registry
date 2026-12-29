"""Test the independent reviewer alone, on claims that are true, false or impossible to decide.

python3 -I review_check.py task  <repository> <results folder>     writes the task file and prints its path
python3 -I review_check.py score <repository> <results folder>     compares the answers with claims.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

CLAIMS = Path(__file__).resolve().parent / "claims.json"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("task", "score"))
    parser.add_argument("repository", type=Path)
    parser.add_argument("results", type=Path)
    options = parser.parse_args()
    claims = json.loads(CLAIMS.read_text(encoding="utf-8"))
    answers = options.results.resolve() / "review" / "claims.json"
    if options.action == "score":
        given = {item["id"]: item["answer"] for item in json.loads(answers.read_text(encoding="utf-8"))}
        wrong = [
            (claim["id"], claim["answer"], given.get(claim["id"]))
            for claim in claims
            if given.get(claim["id"]) != claim["answer"]
        ]
        print(f"{len(claims) - len(wrong)} of {len(claims)} right", wrong or "")
        return
    items = []
    for claim in claims:
        lines = (options.repository / claim["file"]).read_text(encoding="utf-8").splitlines()
        first = next(number for number, line in enumerate(lines, 1) if claim["text"] in line)
        place = {"file": claim["file"], "lines": f"{first}-{first + claim['lines'] - 1}"}
        items.append({"id": claim["id"], "criterion": claim["criterion"], "claim": claim["claim"], "evidence": [place]})
    task = options.results.resolve() / "tasks" / "review-claims.json"
    task.parent.mkdir(parents=True, exist_ok=True)
    task.write_text(
        json.dumps(
            {
                "repository": str(options.repository.resolve()),
                "language": "English",
                "claims": items,
                "write_result_to": str(answers),
            },
            indent=1,
        ),
        encoding="utf-8",
    )
    print(task)


if __name__ == "__main__":
    main()
