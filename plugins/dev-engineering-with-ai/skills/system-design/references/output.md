# The documents

The reader is an architect or a team lead who was not in the conversation. They read `architecture.md`
once and know what was chosen, why, what it costs and what is uncertain. Write it in the user's language,
in short plain sentences, without the schema of the database or lists of fields.

## docs/architecture.md

Keep the order of the sections, translate the headings, drop a section only if it says nothing. The
comments mark blocks that `design.py build` fills: write them empty, each on its own line, and never edit
what is inside. Everything between them is yours: about 800–1500 words, without the tables. For one
application with one database half of that is enough: join the sections that would have two sentences.

Write a computed number inside a sentence as `<!-- =monthly_cost --><!-- / -->`, in the decisions too.
`build` puts the number there and keeps it right; a reader sees only the number. A number typed by hand
goes stale with the next changed answer, and nobody notices.

```markdown
# <Name>: architecture

## Summary

<Four or five sentences or points: what is built and for whom, the main choice, what it costs a month,
what breaks first, what is still uncertain. If a finished product could do the job, that comes first.>

## Problem and limits

<Problem, sign of success, three scenarios, what is not built, what was given.>

## What matters most

<The three qualities, each as a sentence with a number, and what gives way to them.>

<!-- goals -->
<!-- /goals -->

## The system and its surroundings

<!-- diagram:context -->
<!-- /diagram:context -->

## Parts

<One paragraph that leads through the diagram along the main scenario.>

<!-- diagram:containers -->
<!-- /diagram:containers -->

<!-- parts -->
<!-- /parts -->

## Ready-made services

<!-- choices -->
<!-- /choices -->

## Where it runs

<!-- diagram:deployment -->
<!-- /diagram:deployment -->

## Numbers

<!-- numbers -->
<!-- /numbers -->

<Which number led to which decision. Link to architecture/estimates.md.>

## Cost

<!-- budget -->
<!-- /budget -->

<The largest items and what would lower them. Say that taxes and the work of people are not in it.>

## Data

<Where the data lives, what is strict and what may lag, how an operation stays whole.>

## When something fails

<A table: what fails, what the user sees, what the system does. Then standstill and loss of data for the
three cases: a zone or machine, damaged data, a region.>

## Security and personal data

## Release and operation

<What is measured, who is on call, how to release, the test environment, how to move from the old system.>

## What breaks first

<At ten times the load, in order, and when growth gets there.>

## Decisions that are hard to undo

<A list with links to decisions/.>

## Next steps

<See below.>
```

An extra diagram gets its own block, `<!-- diagram:<id> -->`, in the section it explains.

## docs/decisions/NNNN-title.md

One page for each decision that is hard to undo, usually two to five. Continue the numbering of the
folder. The title is the decision itself: "One PostgreSQL database for everything". The headings stay in
English, because other tools read them.

```markdown
# NNNN. <The decision as a phrase>

- Status: proposed
- Date: YYYY-MM-DD

## Context
<The facts and numbers that forced a choice.>

## Options considered
<At least two real ones, each with what it costs.>

## Decision
<What was chosen, and why it beat each other option.>

## Consequences
<What gets easier, what gets harder, what would make us return to this.>
```

The status becomes `accepted` when the user says so, not before.

## Next steps

In this order, only those that apply. No estimates in days: nobody has a basis for them yet.

1. **Check the assumptions** at the top of `assumptions.md`: which ones, how, and what changes if they
   are wrong.
2. **Ask people:** the questions for the business, the lawyer, security, each with the decision that
   waits for it.
3. **Settle the disputed choices.** If the plugin `decision-debate` is installed, offer it for a choice
   where two options are close: `/decision-debate:decision-debate <question>`.
4. **Build the smallest path through the whole system:** one scenario, through every part that the main
   risk depends on.
5. **Prove it:** the load test, the failure and the recovery that question 30 named.
