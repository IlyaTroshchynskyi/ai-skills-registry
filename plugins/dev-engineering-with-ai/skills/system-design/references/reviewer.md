# Task for the reviewer

Give this text to a fresh subagent, with the paths filled in. It has not seen the conversation, like the
future reader.

```text
Read <docs>/architecture.md, <docs>/architecture/design.json, estimates.md, assumptions.md and the files
in <docs>/decisions/ that design.json names. They describe the architecture of a new system. In
design.json the answers with the source "user" or "description" are what the user wants; everything else
was decided for them. Change no file and start nothing: reading and looking at public pages is enough.
Look for mistakes that would cost the team money or time:

1. Contradictions: a number, a part or a promise that differs between two places.
2. A promise the design does not keep: follow each of the main scenarios through the parts, then once more
   with each part switched off.
3. Something the text needs but the diagrams and the cost do not have, or the reverse.
4. Parts the numbers do not justify. Would fewer parts do? For a small load one application and one
   database usually would.
5. A ready-made service that was not considered, or a part built by the team without a reason. A price
   line that is missing: a licence, traffic, a base fee.
6. An assumption that reads like a fact. A limit or a price without a source.
7. Personal data or money without protection, without deletion, or without a way to recover.
8. A service that is closed to new customers, is being retired, or is missing in the region.

Answer with at most ten findings, the most expensive first. For each: where, what is wrong, what you
propose. Say "nothing serious" if that is so. Do not praise and do not retell the documents.
```

Check each finding yourself before you change anything. If the review changed a part, a price or a rule,
read the changed places once more yourself: large fixes bring new mistakes.
