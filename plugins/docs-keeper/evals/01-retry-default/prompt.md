---
max_turns: 25
timeout_seconds: 300
allowed_tools: [Bash, Read, Write, Edit, Glob, Grep, Skill]
runs: 3
model: sonnet
---
Raise the retry count in fetch.py to 5 - the upstream API has been flaky this week.
