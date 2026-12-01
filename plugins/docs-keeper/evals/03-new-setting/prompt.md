---
max_turns: 25
timeout_seconds: 300
allowed_tools: [Bash, Read, Write, Edit, Glob, Grep, Skill]
runs: 3
model: sonnet
---
Add a REQUEST_TIMEOUT environment setting to client.py: seconds, default 10, applied to every request.
