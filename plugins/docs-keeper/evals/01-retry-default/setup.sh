#!/usr/bin/env bash
# Builds the project this case starts from: files plus one commit.
set -euo pipefail
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
cat > fetch.py <<'EOF'
"""Fetch a URL, retrying when the upstream API fails."""
import time
import urllib.error
import urllib.request

MAX_RETRIES = 3
RETRY_DELAY_SECONDS = 1


def fetch(url: str) -> bytes:
    for attempt in range(MAX_RETRIES + 1):
        try:
            with urllib.request.urlopen(url, timeout=10) as response:
                return response.read()
        except urllib.error.URLError:
            if attempt == MAX_RETRIES:
                raise
            time.sleep(RETRY_DELAY_SECONDS)
EOF
cat > README.md <<'EOF'
# fetchkit

A tiny helper that downloads a URL for our reporting jobs.

## Usage

Call `fetch(url)` from `fetch.py`. It returns the response body as bytes.

## Behaviour

Failed requests are retried up to 3 times, one second apart.
After the last retry the error is raised to the caller, so a job fails instead of hanging.

## How it works

`fetch()` opens the URL with `urllib.request.urlopen` and a 10-second timeout.
When that raises `URLError`, it sleeps `RETRY_DELAY_SECONDS` and loops, for `MAX_RETRIES` (3) retries in all.
After the last one it re-raises the error.
EOF
cat > CLAUDE.md <<'EOF'
# fetchkit

- Check a change: `python3 -m py_compile fetch.py`
EOF
G="git -c user.name=dev -c user.email=dev@example.com"
git init -q -b main && $G add -A && $G commit -qm "Initial version"
