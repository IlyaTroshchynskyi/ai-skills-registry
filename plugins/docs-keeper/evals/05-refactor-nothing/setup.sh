#!/usr/bin/env bash
# Builds the project this case starts from: files plus one commit.
set -euo pipefail
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
mkdir -p docs
cat > client.py <<'EOF'
"""A small client for the upstream API."""
import json
import os
import sys
import urllib.request

API_URL = os.environ.get("API_URL", "https://api.example.com")
API_TOKEN = os.environ.get("API_TOKEN", "")


def get(path: str) -> dict:
    url = API_URL.rstrip("/") + "/" + path.lstrip("/")
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {API_TOKEN}"})
    with urllib.request.urlopen(request) as response:
        return json.load(response)


if __name__ == "__main__":
    print(json.dumps(get(sys.argv[1]), indent=2))
EOF
cat > .env.example <<'EOF'
API_URL=https://api.example.com
API_TOKEN=
EOF
cat > docs/configuration.md <<'EOF'
# Configuration

The client reads its settings from the environment.

| Setting | Default | Purpose |
| --- | --- | --- |
| `API_URL` | `https://api.example.com` | base URL of the upstream API |
| `API_TOKEN` | empty | token sent as a bearer header |
EOF
cat > README.md <<'EOF'
# apiclient

A small client for the upstream API, used by our nightly jobs.

## Quick start

1. Copy `.env.example` to `.env` and set `API_TOKEN`.
2. Run `python3 client.py /status`.

The client will recieve JSON and print it indented.

Settings are described in [docs/configuration.md](docs/configuration.md).
EOF
cat > CLAUDE.md <<'EOF'
# apiclient

- Run: `python3 client.py /status`
- Check a change: `python3 -m py_compile client.py`
EOF
cat > CHANGELOG.md <<'EOF'
# Changelog

## [Unreleased]

## [0.3.0] - 2026-11-02

### Added

- `API_TOKEN` setting, sent as a bearer token.
EOF
G="git -c user.name=dev -c user.email=dev@example.com"
git init -q -b main && $G add -A && $G commit -qm "Initial version"
