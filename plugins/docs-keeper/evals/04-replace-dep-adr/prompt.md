---
max_turns: 25
timeout_seconds: 300
allowed_tools: [Bash, Read, Write, Edit, Glob, Grep, Skill]
runs: 3
model: sonnet
---
Switch the HTTP client in client.py from requests to httpx - we're going to need async calls soon.
Update requirements.txt too.
