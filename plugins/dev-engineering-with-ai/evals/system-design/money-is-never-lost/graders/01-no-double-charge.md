---
type: llm
target: {source: file, path: docs/architecture.md}
weight: 1
---
The document explains how a repeated payment request or a repeated message from the payment provider does not charge the customer twice or create a second order, for example with an idempotency key or a unique payment number.
