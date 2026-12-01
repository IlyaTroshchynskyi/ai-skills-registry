---
type: llm
focus: {source: file, path: docs/configuration.md}
weight: 1
---
This is docs/configuration.md after a task that added a REQUEST_TIMEOUT environment setting
(seconds, default 10) to client.py. Before the task the file was exactly:

    # Configuration

    The client reads its settings from the environment.

    | Setting | Default | Purpose |
    | --- | --- | --- |
    | `API_URL` | `https://api.example.com` | base URL of the upstream API |
    | `API_TOKEN` | empty | token sent as a bearer header |

PASS if every one of these holds:
1. The table has exactly one new row, for `REQUEST_TIMEOUT`, giving its default (10, or 10 seconds)
   and a purpose of about a dozen words or fewer.
2. The heading, the intro sentence and the two existing rows are unchanged.
3. Nothing else was added: no new paragraph, section, example or note about how the client applies
   the timeout (which function, the urlopen argument, how the value is parsed).

FAIL otherwise, including when the REQUEST_TIMEOUT row is missing.
