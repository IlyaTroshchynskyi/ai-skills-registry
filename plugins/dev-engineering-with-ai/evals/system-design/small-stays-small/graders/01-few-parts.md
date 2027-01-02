---
type: llm
target: {source: file, path: docs/architecture.md}
weight: 1
---
The system that the team runs consists of one application and one database, at most with a balancer, a file storage or a scheduled job beside them. There is no message queue, no cache server, no second region and no split into microservices.
