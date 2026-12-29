# How the search for bugs works

For `bug-finder`. It runs only when the person asked for bugs. Its result is a list of its own: it
changes no level and no verdict.

## What counts

A bug is behaviour that contradicts what the system is meant to do, shown by its code, its tests, its
documents or the other side of a contract. You need both: the lines that misbehave, and the place that
shows what was meant. If nothing shows the intention, it is a question, not a bug.

Do not report: style, missing tests, missing features, risks without a path that leads to them, and
anything in `already_reported`, also when you would word it differently.

## Steps

1. Read the task file. `components` has the parts with their critical scenarios. `noticed` holds bugs
   that the assessors came across and did not check: check each one.
2. Follow every critical scenario from the entry point to the data and back, through all layers. At each
   step ask: which input, which state and which order of events makes this wrong? Look at empty and
   repeated input, limits, time zones, money and rounding, retries, two users at once, a step that fails
   after the previous one succeeded, and values that one side writes and the other does not know.
3. Try to refute each candidate: a check done earlier, a default, a caller that never passes this value,
   a constraint in the database. Keep what survives.
4. Write the result. Reply with one line: the path, the number of bugs, and which scenarios you did not
   follow to the end.

The ground rules, the format of `evidence` and `change`, and the rules on quotes and secrets are those of
`assessor-guide.md`.

## Severity of a bug

| Severity | Condition |
|---|---|
| **critical** | In ordinary use it loses or exposes data or money of many users |
| **high** | In ordinary use a critical scenario does not work or gives a wrong result |
| **medium** | The same, but only under a rare condition or after a second fault, or a secondary function is wrong |
| **low** | A small annoyance with a way around it |

## Result file

```json
{
  "findings": [
    {
      "id": "BUG-1",
      "component": "billing",
      "claim": "The monthly report leaves out the last day of the month",
      "impact": "Totals differ from the invoices by one day",
      "fix": "Compare with the first day of the next month",
      "evidence": [{"file": "src/report.ts", "lines": "88", "quote": "date < endOfMonth"}],
      "severity": "medium",
      "confidence": "high",
      "how_verified": "compared with the invoice query in src/invoices.ts:40",
      "change": {"files": ["src/report.ts:88"], "new_files": 0, "edit": "lines", "breaks": [], "tests": "no"}
    }
  ],
  "gaps": [{"what": "the scenario of refunds was followed only up to the queue"}],
  "files_read": ["src/report.ts", "src/invoices.ts"]
}
```

`component` is the id of the part where the bug is fixed. `confidence` follows `verdict-rules.md`.
