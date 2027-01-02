# Evals of system-design

Three requests with everything the twelve questions would ask, and "don't ask me anything" at the end, so
that a run needs no person. Each asks whether the numbers decide, in both directions: the first design has to
stay small, the third has to grow.

| Case | The trap |
| --- | --- |
| `small-stays-small` | 200 employees and a strict rule against double booking: a queue, a cache or a second region would look professional and be wrong |
| `money-is-never-lost` | payment and order live in two systems, and each message may come twice |
| `large-load-is-computed` | traffic and storage cost more than machines, and two ready-made services are too expensive at this size |

## Run

From `plugins/dev-engineering-with-ai/`:

```bash
claude plugin eval . --eval-dir evals/system-design --ablation none --judge-model sonnet --no-publish \
  --allow-tools Bash Write Edit WebFetch WebSearch Agent
```

Each run is a full design with searches and a review, so it takes many minutes and costs accordingly:
start with `--case small-stays-small`. The runs are billed to you.

The graders read the files of the run, not the conversation. What they cannot judge is whether the
questions are pleasant to answer: try the skill yourself after a change of step 2.
