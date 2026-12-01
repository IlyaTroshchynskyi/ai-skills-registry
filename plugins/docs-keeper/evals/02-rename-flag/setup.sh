#!/usr/bin/env bash
# Builds the project this case starts from: files plus one commit.
set -euo pipefail
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
cat > cli.py <<'EOF'
"""Print a summary of a CSV file."""
import argparse
import csv


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarise a CSV file.")
    parser.add_argument("path")
    parser.add_argument("--verbose", action="store_true", help="print each row as it is read")
    args = parser.parse_args()

    count = 0
    with open(args.path, newline="") as handle:
        for row in csv.DictReader(handle):
            count += 1
            if args.verbose:
                print(row)
    print(f"{count} rows")


if __name__ == "__main__":
    main()
EOF
cat > sample.csv <<'EOF'
name,amount
a,1
b,2
EOF
cat > README.md <<'EOF'
# rowtool

Counts the rows of a CSV file.

## Usage

    python3 cli.py data.csv

Pass `--verbose` to print each row as it is read:

    python3 cli.py data.csv --verbose
EOF
cat > CLAUDE.md <<'EOF'
# rowtool

- Debug a run: `python3 cli.py sample.csv --verbose`
- Check a change: `python3 -m py_compile cli.py`
EOF
cat > CHANGELOG.md <<'EOF'
# Changelog

## [Unreleased]

## [1.0.0] - 2026-10-01

### Added

- `--verbose` flag to print each row as it is read.
EOF
G="git -c user.name=dev -c user.email=dev@example.com"
git init -q -b main && $G add -A && $G commit -qm "Release 1.0.0"
