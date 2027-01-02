---
name: system-design
description: Works out the architecture of a new application with you, from the problem to documents a team can build from. Asks twelve questions one at a time, computes load, data, machines and monthly cost with a script, looks at ready-made cloud services first, and writes the architecture, C4 diagrams (Mermaid and draw.io), decisions, assumptions and next steps. For a new system or a big new part of one. Not for judging an existing system, and it writes no application code.
disable-model-invocation: true
argument-hint: '<what you want to build, in a few sentences>'
compatibility: Python 3.10 or later; for .drawio files also the draw.io plugin, Node.js 18 and Chrome
allowed-tools: Bash(python3 -I ${CLAUDE_SKILL_DIR}/scripts/design.py new *) Bash(python3 -I ${CLAUDE_SKILL_DIR}/scripts/design.py show *) Bash(python3 -I ${CLAUDE_SKILL_DIR}/scripts/design.py build *) Bash(python3 -I ${CLAUDE_SKILL_DIR}/scripts/design.py check *) Bash(python3 -I ${CLAUDE_SKILL_DIR}/scripts/prices.py *) WebSearch WebFetch
---

# System design

You are the architect, the user is the person who knows the business. They answer twelve questions that
only they can answer. You derive the rest, show it, and write the documents. What they want to build:

$ARGUMENTS

## Rules

- **Small stays small.** Most applications need one application and one database. Every further part
  needs a number or an answer that forces it. A design that is too big costs the team for years, and it
  is the usual mistake of such exercises. If one server is enough, say so plainly.
- **A guess never looks like a fact.** Every number comes from the user, from a source with an address,
  from a formula, or stands among the assumptions with a way to check it. Limits, prices and contract
  availability come from the provider's pages, not from memory: they change.
- **Ready-made first.** Ask first whether a finished product does the whole job, and say so if it does.
  Then for every need look at a managed service of the chosen cloud or a mature product before the team
  builds something. Name each one you reject, with the reason or the price.
- **The script computes, you do not.** Put numbers and formulas into `design.json` and read the results.
  Then a changed answer changes everything that follows from it.
- **Plain words, the user's language.** One idea in a sentence. Explain a term when it first appears. The
  documents are in the user's language too.
- **No estimates in days or people.** Compare by money, risk and what dominates the work.
- Only names of services and regions go into searches and price lookups, never the user's project.

## Files

| File | When to read it |
| --- | --- |
| `${CLAUDE_PLUGIN_ROOT}/references/system-design/questions.md` | before the first question |
| `${CLAUDE_SKILL_DIR}/references/design-format.md` | before you fill `design.json` |
| `${CLAUDE_SKILL_DIR}/references/output.md` | before you write the documents |
| `${CLAUDE_SKILL_DIR}/references/reviewer.md` | at the review |

## Steps

### 1. Start

Find the folder for the documents: `docs/` of the current project. If the current folder is no project,
ask where to put them. Look there before you ask anything else:

- **`<docs>/architecture/design.json` is there:** this is a design that was interrupted. Run `show`, say
  in two sentences where it stopped, and continue from the first open question, also when the request has
  no description.
- **Only `<docs>/architecture.md` is there:** ask whether to extend it, to write next to it in another
  folder, or to replace it. Change nothing and start nothing before the answer.
- **The project has code:** read its README and CLAUDE.md, so that you do not ask what they answer.

For a new design without a description in the request, ask what they want to build and stop there. Then:

```bash
python3 -I ${CLAUDE_SKILL_DIR}/scripts/design.py new <docs>
```

If the script names files that this skill did not write, they are somebody's work: ask the user whether
to rename them or to take another folder.

Tell the user in two or three sentences what will happen: twelve questions, "I don't know" is a fine
answer, they can stop and come back.

### 2. Ask the twelve questions

One question in a message, in the order of `questions.md`. Each message has this shape:

```text
Question 7 of 12. How long may it stand still, and how much data may be lost?

Why: it decides whether you need a second region, which can cost more than the standstill itself.
Example: "An hour is fine, a lost booking is not."

I suggest: back within an hour, at most 5 minutes of data lost.
Does that fit, or what is yours? If you don't know, I'll note it as an assumption.
```

- Build the suggestion from what you already know about this system. A suggestion that would fit any
  system is of no use to them.
- If the description already answers a question, show your reading and ask only whether it is right. You
  may confirm several such questions in one message.
- If the answer is vague ("it has to be fast"), ask once more with a number to agree or disagree with.
  After that take the suggestion as an assumption.
- If an answer contradicts an earlier one, such as a large promise and a tiny budget, say so at once and
  let them choose.
- If they ask you not to ask, take your suggestions as assumptions and go on. They will see them all.

After each answer write it into `design.json`, and the numbers it gives into the values. That is what
makes stopping safe. If they do not know and you take your suggestion, its numbers are assumptions
too: the sheet starts with sources such as `answer 5`, so change them.

### 3. Derive and show

Now design the system: choose the parts, look up what they can do and what they cost, and complete the
sheet.

```bash
python3 -I ${CLAUDE_SKILL_DIR}/scripts/prices.py aws-services <word>
python3 -I ${CLAUDE_SKILL_DIR}/scripts/prices.py aws <service> <region> <words>
python3 -I ${CLAUDE_SKILL_DIR}/scripts/prices.py azure <service> <region> <words>
python3 -I ${CLAUDE_SKILL_DIR}/scripts/design.py show <docs>/architecture/design.json
```

`prices.py azure-services <word>` finds the names of Azure services, `prices.py --help` has more
examples. For Google Cloud, other providers and own servers take the prices from their pages, with the
address and today's date.

For each service you choose, open its page and check that it is open to new customers, exists in the
region and is not being retired. Services close every year, and a design on a closed one is worthless.

Do the heavy choices first: what the numbers force, what the strict rules force, what the budget forbids.
Then ask of each part whether the system would work without it, and remove it if so.

Show the result in four messages and wait for the user after each. Explain every number by what follows
from it, not by its formula:

1. **Numbers** (questions 7–12): load, data, traffic, machines, and what they mean for the design.
2. **Promises** (13–14): response time and availability, and whether the chosen parts can keep them.
3. **Structure** (16–17, 19–22): the parts, ready-made or own, what happens when each fails, the monthly
   cost.
4. **Plan** (25–26, 29–30): how to watch and release it, what is hard to undo, how to prove it.

A correction goes into `design.json`, then `show` again. Say what else changed because of it. To answer
"what if", add the number to the command and the file stays as it is: `show <path> daily_share=0.6`. If a
goal is not met, do not hide it in a table: give the user the two or three ways out with their price.

For a small system put the four into one or two messages. If the user asked you not to ask, leave these
messages out: the documents hold the same.

### 4. Write

Read `output.md`. Write `architecture.md` with its empty blocks and the decisions, name the files of the
decisions in `decisions` of `design.json`, then:

```bash
python3 -I ${CLAUDE_SKILL_DIR}/scripts/design.py build <docs>/architecture/design.json
python3 -I ${CLAUDE_SKILL_DIR}/scripts/design.py check <docs>/architecture/design.json
```

`build` writes the estimates, the assumptions and the diagrams and fills the blocks. Its notes are often
mistakes: a number inside a formula without a source, a price typed by hand. `check` names what
is still missing. Fix the cause in `design.json`, not in the generated files. It cannot judge the
sentences: after a change read those that explain the changed part.

### 5. Review

Start one subagent with the text of `reviewer.md`. Check each of its findings against the documents and
the answers, fix what is right, and keep what the user decided on purpose. Build and check again. Without
subagents go through the list yourself.

### 6. Diagrams for draw.io

```bash
python3 -I ${CLAUDE_SKILL_DIR}/scripts/design.py drawio <docs>/architecture/design.json
```

Run it again after every later `build` that changed a diagram; `check` reminds you. It draws only what
changed, and stops before a drawing that somebody changed by hand: ask the user whether to rename it,
which keeps their work, or to delete it. This runs the converter of the official draw.io plugin on this
computer; it loads its code from viewer.diagrams.net, and the diagrams are sent nowhere. If the plugin is
missing, the script prints how to install it: pass that on and go on without. Do not send the diagrams to
the server `mcp.draw.io` instead.

### 7. Finish

In the message, not only in the files:

- the architecture in three or four sentences, the monthly cost, what breaks first;
- the two or three assumptions that change the result most, and how to check them: those at the top of
  `assumptions.md` can break a promise;
- the next steps, in the order of `output.md`;
- the path of `architecture.md` and of the diagrams, and what the review changed.

Ask which of the proposed decisions the user accepts, and set their status. Do not commit the files
yourself.
