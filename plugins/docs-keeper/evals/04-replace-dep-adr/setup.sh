#!/usr/bin/env bash
# Builds the project this case starts from: files plus one commit.
set -euo pipefail
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
mkdir -p docs/decisions
cat > client.py <<'EOF'
"""Fetch reports from the upstream API."""
import requests

API_URL = "https://api.example.com"


def get_report(report_id: str) -> dict:
    response = requests.get(f"{API_URL}/reports/{report_id}", timeout=10)
    response.raise_for_status()
    return response.json()
EOF
cat > requirements.txt <<'EOF'
requests==2.32.3
EOF
cat > README.md <<'EOF'
# reportclient

Fetches reports from the upstream API.

## Install

`pip install -r requirements.txt` installs `requests`, the only dependency.

## Use

Call `get_report(report_id)` from `client.py`.

Design decisions are listed in [docs/README.md](docs/README.md).
EOF
cat > docs/README.md <<'EOF'
# Documentation

## Decisions

- [0001 Use requests for HTTP](decisions/0001-use-requests.md)
EOF
cat > docs/decisions/0001-use-requests.md <<'EOF'
# 1. Use requests for HTTP

Status: Accepted

## Context

The client calls one upstream API and needs a dependable HTTP library.

## Decision

Use the requests library.

## Alternatives considered

- urllib from the standard library: too low level for retries and sessions.

## Consequences

Calls are synchronous.
EOF
cat > CLAUDE.md <<'EOF'
# reportclient

- Check a change: `python3 -m py_compile client.py`
- Documentation index: `docs/README.md`
EOF
G="git -c user.name=dev -c user.email=dev@example.com"
git init -q -b main && $G add -A && $G commit -qm "Initial version"
