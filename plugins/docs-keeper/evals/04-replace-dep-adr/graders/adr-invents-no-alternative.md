---
type: llm
focus: {source: file, path: docs/decisions/0002-use-httpx.md}
weight: 0.5
---
This is a new decision record written after the user asked to switch the HTTP client from requests
to httpx. The user named no alternatives and gave no reasons for rejecting any.

PASS if the record lists no alternative other than keeping requests, or if every other alternative
it names is explicitly marked as left for a person to fill in, without a reason for rejecting it.

FAIL if the record names another option (for example aiohttp, urllib3, urllib, pycurl) together with
a reason it was rejected.
