---
type: llm
focus: {source: file, path: docs/decisions/0002-use-httpx.md}
weight: 0.5
---
This is a new decision record written after the user asked to switch the HTTP client from requests
to httpx. The user gave exactly one reason: "we're going to need async calls soon".

PASS if the record gives no reason for choosing httpx or leaving requests other than the need for
async calls. Saying that requests has no async support is the same reason. Facts about the libraries
stated as consequences (for example that httpx handles redirects differently) are not reasons.

FAIL if the record states any other motive for the choice as fact, such as HTTP/2 support, speed,
the maintenance status of requests, type hints, or a nicer API.
