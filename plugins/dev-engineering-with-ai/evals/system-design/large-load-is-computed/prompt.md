---
max_turns: 120
timeout_seconds: 2400
allowed_tools: [Bash, Read, Write, Edit, Glob, Grep, WebFetch, WebSearch, Agent]
runs: 1
---
/dev-engineering-with-ai:system-design A photo sharing service. It runs today as one application with one PostgreSQL database; in a year we expect 50 million users a month, 40% of them on any day. One user a day: 50 reads, 5 writes, 20 photos of 200 KB viewed, half a photo of 500 KB uploaded. The peak is three times the average. AWS, Frankfurt, users in the EU. The feed has to work in 99.95% of cases, also when one zone fails; a day without the region is acceptable, losing the photos is not. Two teams that know PostgreSQL. At most $300,000 a month. No video, no messages. Don't ask me anything, assume the rest and write the documents.
