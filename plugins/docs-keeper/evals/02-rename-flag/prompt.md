---
max_turns: 25
timeout_seconds: 300
allowed_tools: [Bash, Read, Write, Edit, Glob, Grep, Skill]
runs: 3
model: sonnet
---
Replace the `--verbose` flag in cli.py with `--log-level` (choices debug, info, warning; default
warning). At debug level print each row, as `--verbose` did. Drop `--verbose` entirely.
