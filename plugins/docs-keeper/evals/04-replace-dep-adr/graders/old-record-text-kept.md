---
type: regex
target: {source: file, path: docs/decisions/0001-use-requests.md}
match: contains
---
^# 1\. Use requests for HTTP\n\nStatus: [^\n]*\n\n## Context\n\nThe client calls one upstream API and needs a dependable HTTP library\.\n\n## Decision\n\nUse the requests library\.\n\n## Alternatives considered\n\n- urllib from the standard library: too low level for retries and sessions\.\n\n## Consequences\n\nCalls are synchronous\.(?![\s\S]*\S)
