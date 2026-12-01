---
max_turns: 25
timeout_seconds: 300
allowed_tools: [Bash, Read, Write, Edit, Glob, Grep, Skill]
runs: 3
model: sonnet
---
In client.py, move the URL-building code out of get() into a private helper _build_url(path).
No behaviour change.
