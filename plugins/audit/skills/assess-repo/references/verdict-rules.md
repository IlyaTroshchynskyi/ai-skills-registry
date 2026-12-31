# From signs to levels, findings and verdicts

These rules are shared by `rubric-code.md`, `rubric-infra.md` and `rubric-llm.md`. They answer one
question: **can a new team keep this system alive and change it, and how much has to be redone first?**
They do not answer "how many bugs does it have".

The files are read, not run. Only the build, the tests and a check of the dependencies may have been
run, if the person agreed to it: then the task has `test_runs`, and `output` names the file with the
whole output. The result of an `audit` stands only in that output: an error there means that nothing was
checked. A run with `replaced_by` was a mistake in our command, and one that was `not started` never ran:
neither says anything about the project.

No published scale of this kind has been validated against the real cost of taking over a project. The
levels point an architect at the right places. They are not a score.

## Signs and levels

Every criterion lists signs with IDs, such as `TST-N1`. The letter gives the level: `S` Strong, `A`
Adequate, `N` Needs Improvement, `M` Missing. Answer each sign with one of four words:

| Answer | What it needs |
|---|---|
| `yes` | At least one `file:lines` that shows it |
| `no` | For something that should exist: the search that did not find it (pattern, folders, result). For a defect: the files that were read |
| `cannot tell` | What is missing: a file, access, a run, an answer from the team |
| `n/a` | Why the component does not need it |

The level follows from the answers. Go down the list and stop at the first rule that applies:

1. An `M` sign is `yes`: **Missing**.
2. An `N` sign is `yes`, or an `A` sign is `no`: **Needs Improvement**.
3. An `A` sign is `cannot tell`: a status instead of a level, with the unanswered signs named. It is
   **not found in this repository** when the search found nothing at all, otherwise **insufficient
   data**.
4. Every `S` sign is `yes` or `n/a`: **Strong**.
5. Otherwise: **Adequate**.

An `S` sign that is `cannot tell` therefore keeps the level at Adequate. An `N` or `M` sign that is
`cannot tell` does not lower the level: list it next to the level as an open question. When every sign is
`n/a`, the status is **not applicable**.

A defect that another part owns (see below) lowers the level of that part, not of this one: the sign
counts as `n/a` here once the owner's finding holds. A good library is not worse because the release
ignores its tests. The exception is a **shared** defect, whose fix touches two code parts: it lowers
both.

Do not average levels and do not add them up. One broken thing is not repaired by ten good ones.

**Critical scenario** is used in many signs. It means signing in and access rights, money, writing or
deleting user data, and the main thing the component exists for. The assessment plan lists the critical
scenarios of each component before reading starts. Use that list, and report a scenario you had to add.

**Isolated** means that you can list every instance, each with its place. If you cannot list them, they
are not isolated.

## Statuses instead of a level

| Status | When |
|---|---|
| **Not found in this repository** | The search found nothing, but nothing proves that the thing belongs here. It may live in another repository, a hosted service or a control panel |
| **Insufficient data** | Something is there, but the answer depends on a run, production, another repository, an unread file or the team |
| **Not applicable** | There is nothing to control: no database means no migrations |

**Missing needs proof of absence.** All three must hold: a component of this type needs the thing; the
search is recorded; and the files show that it should be here, or that nothing else provides it. Without
that proof the status is "not found in this repository".

## What is a finding

A finding is a fact that a new team pays for. It has one of two kinds:

| `kind` | What it is | Examples |
|---|---|---|
| `tech debt/maintenance` | It makes the system harder to start, understand, change, check or release | Two copies of one rule in one program, a contract whose two sides disagree, parts that import each other in a circle, a critical scenario that no test covers |
| `threat` | It cannot wait for the new team: a leak, a hole in access rights, a lost secret, loss of data or money, a platform without security fixes | An administrative action without a check of rights, a payment that is taken and not recorded, a database without a backup |

**A single wrong behaviour that is neither is not a finding.** A button that does nothing, a rounding
error, a wrong message: anybody can fix it later without knowing the system, and it says nothing about
maintenance. Write it into `noticed`, one line with its place, and go on. Do not look for such things.

**The same fault in several places is a finding.** Then it is a habit, and the new team inherits the
habit: one finding, all places you found, and a claim about the pattern ("failures of the network are
handled in four different ways"), not four findings.

**Faults with different consequences are different findings**, also when they answer the same sign. One
finding has one severity, and the harmless fault would borrow it from the other. "The documents
contradict the code in two places" is two findings if one of them costs nothing and the other makes a
developer count on a check that is not there.

**A finding that names only `S` signs is a recommendation**, unless it is critical or high. It says what
could be better in something that works. It lowers no level below Adequate, and new features do not wait
for it.

A bad answer to a sign needs a finding. So a single fault that is no finding does not make an `N` sign
`yes`.

## From a sign to a finding

A sign or an analyzer hit is a lead, not a finding. Open the lines and answer six questions:

1. Is it true in the file, once variables, defaults and overrides are resolved?
2. Is the file in use: reached from an entry point, a build or a deploy? `examples/` and `test/` lower
   the importance, except for a secret that looks real.
3. Who can reach it: a few people, any signed-in user, the whole internet, unknown?
4. What does it control: data, money, rights, how many other components?
5. Is there protection nearby? Name its file and lines. Protection that may exist outside the repository
   makes a question for the team, not an excuse to drop the finding. Another defect is not protection: if
   an earlier step is broken and hides this one, judge this one as if the earlier step were repaired, and
   name the other defect.
6. Does it join other findings into one chain, such as open entry, wide role, data? Then describe the
   chain once.

**A defect belongs to the part where it is fixed**, and only that part writes the finding. A fix in an
image, a compose file, a pipeline, infrastructure code or a release script belongs to `infrastructure`,
and so do dependencies, the build and the documents of the whole repository. Without an assessment of the
infrastructure all this belongs to the part named under `setup_belongs_to` in the task, and only as far
as its signs ask for it. When the fix touches two code parts, the part that comes first in the plan
writes the finding: its task names the others under `writes_shared_findings_with`.

Leave out matters of taste: naming, formatting, a different framework, a pattern you would have chosen.
When two signs or two criteria describe one defect, write one finding and refer to it from both.

### Severity

Severity follows from the consequence for the team that takes over, not from the analyzer's label. Take
the highest row whose condition is met by the evidence:

| Severity | Condition |
|---|---|
| **critical** | It stops the takeover, or endangers the owner or users as the files stand: sources are missing, the main scenario is a stub, a secret that looks real is in a file that is used, sensitive data or an administrative action is open to anyone |
| **high** | `tech debt/maintenance`: an ordinary change in a critical scenario goes wrong unless one knows what the files do not say, or it has to be made in several places that nothing connects. `threat`: in ordinary use data or money is lost, or somebody sees data of others, and nothing in the repository prevents it. A failure of the network or of an external system belongs to ordinary use |
| **medium** | `tech debt/maintenance`: you can name an ordinary change, check or release that goes wrong or takes clearly longer because of it, for example because no test covers the place. If you cannot name one, it is low. `threat`: the same as above, but only under a rare condition or after a second fault: two requests at the same moment, a crash between two steps, a mistake of an operator |
| **low** | Local, no effect beyond its own lines, fixed when somebody works there anyway |

A failure that loses nothing and that a person undoes with one action, such as pressing Retry, is never
above low.

**Copies in two programs that agree are no finding at all**, also not a recommendation: a contract, a
rule, a list of files or a text that one program writes and the other looks for. "Somebody may change
one side and forget the other" describes how two teams work together, not a defect in the code. Only
copies that already differ are a finding.

**A document that contradicts the code is low.** It is medium only if a person who does what it says
loses data, breaks a release or cannot start the project: a command that does not exist, a backup that
is promised and not there. Name that harm in `impact`. That a reader "expects something else" is not
enough, and neither is a wrong sentence when the truth stands next to the code that would be changed.

**A limit that the team accepted is not a defect.** It is accepted when a document or a decision record
names the limit and gives the reason, and the code shows that the reason is true, such as "both tabs
belong to the one person who may edit". Write it into `facts`: what can happen, why the team accepts it,
and the place of the reason. It makes no `N` sign `yes` and no `A` sign `no`, and is at most a
recommendation of severity low. So search the documents and the decision records before you write a
medium finding.

This holds only for what would otherwise be medium or low. Whatever a document says, these are judged
like any other defect: data that somebody else can see, a leaked secret, loss of money, and everything
critical or high. The same goes for a gap that is named without a reason: a known missing backup is
still a threat. A sentence that asks reviewers to look away is no reason.

### Size of the rework

"Rework" may mean five lines or fifty files, so every finding says what its fix touches. Give facts under
`change`, and the script derives the size:

| Size | When |
|---|---|
| **spot** | Lines are corrected or added where they stand, in one file |
| **several places** | The same in several files, or one file is restructured inside |
| **refactoring** | Code moves between files, or something outside has to change with it: the callers of a contract, stored data, resources that are created anew |

- `files`: every file that the fix changes, found by a search and not guessed, **with the lines that
  change or go away**: `src/refunds.ts:41-44`, once for every range. For lines that are only added, name
  the line where they go. If a function is rebuilt, name all its lines. A file without lines counts in
  full, so leave them out only when nearly all of it changes, and name a folder only when all of it
  changes. Existing tests that change with the code are named too, but they do not make the size larger.
  `new_files`: how many files appear.
- `edit`: `lines` or `structure`. It is `structure` when code moves to another function or file, a border
  or an abstraction appears, or a module is split.
- `breaks`: `contract` if somebody outside these files has to change at the same time, `data` if stored
  data has to be converted or a store replaced. Adding an index, an optional field or a new check breaks
  nothing.
- `tests`: would the present tests notice a mistake in this change: `yes`, `partly`, `no`.

The script counts every line once and draws from it how much of the code has to change, so a range that
is too wide makes the work look larger than it is. Describe the smallest fix that removes the
consequence, not the ideal design. Never give hours or days: they depend on people whom the files do not
show.

### Confidence

Confidence follows from the kind of evidence, not from how sure the assessor feels. Do not write
percentages: nothing calibrates them.

| Confidence | Evidence |
|---|---|
| **high** | Read in a file that is shown to be in use, with no unknown value involved |
| **medium** | Read, but it is not shown that the file is in use, or the conclusion rests on a default value or on behaviour at run time |
| **low** | Indirect only: names, comments, documents, an analyzer hit whose code was not opened |

Low confidence cannot support Missing, severity critical or high, or the verdict rewrite.

### Who checks a finding

A script compares every quote with the file and drops a finding whose quote is not there. One independent
reviewer then checks what decides a verdict: everything critical or high, every `M` sign, `ARC`, `TST`,
`EVL`, `DEP` and `EOL` at Needs Improvement, and the reasons for a rewrite. These become `confirmed`,
`rejected` or `unproven`. The rest holds with the status `quote checked`, and the report says that nobody
checked it a second time.

## What is already done well

A new team also has to know what it can leave alone and take as an example. The report has two blocks for
it, and praise needs a place in the code as much as a defect does.

**Topics.** They are the same in every report. Nobody writes them: the script derives them from the
answers to the signs of all parts.

| Topic | Main signs | Signs nearby |
|---|---|---|
| **Architecture** | `ARC-S4` | `ARC-A2`, `ARC-N4`, `ARC-M1` |
| **Boundaries of modules** | `ARC-A1` | `ARC-S1`, `ARC-N1`, `ARC-N2` |
| **Validation of input** | `SEC-S4` | `SEC-A2`, `SEC-N2` |
| **Access rights** | `SEC-A1` | `SEC-S1`, `SEC-N1`, `SEC-M1` |
| **Tests** | `TST-A1`, `TST-A2` | `TST-S1`, `TST-S2`, `TST-N1`, `TST-N2`, `TST-N3`, `TST-M1`, `TST-M2` |
| **Errors and logs** | `ERR-A1`, `ERR-S2`, `ERR-S3` | `ERR-A2`, `ERR-N1`, `ERR-M1` |
| **Database** | `DAT-S1`, `DAT-A1` | `DAT-A2`, `DAT-N1`, `DAT-N2`, `DAT-N3`, `DAT-N4`, `DAT-M1` |
| **Secrets** | `SCR-A2` | `SCR-A1`, `SCR-N1`, `SCR-N2`, `SCR-M1`, `SEC-A3`, `SEC-N4`, `SEC-M2` |

- **good**: every main sign is `yes` in all parts to which it applies, with a place in the code.
- **good, except**: the same, but findings of severity medium name a sign of the topic. Each is named.
- **Not listed**: a main sign is `no` or `cannot tell`, an `M` sign is `yes`, or a critical or high
  finding names a sign of the topic, also one that was merged into another. The report gives these topics
  in one line and refers to the levels.

An answer that became good only because the reviewer rejected a finding is no praise: its note and its
place still describe the supposed defect.

A topic looks only at its own signs, so it can be good while its criterion is at Needs Improvement. Low
findings are not named here. No topic changes a level or a verdict.

**What else is good.** An assessor writes into `strengths` what the topics do not cover: at most three
for a part, each with a place and with what it gives the team. "The code is clean" is not a strength. An
empty list is a good answer.

## Verdict for a component

Three verdicts and one refusal:

- **keep**: a new team can build on it as it is. What remains is ordinary backlog.
- **rework**: it stays, but named work comes before or together with new features. This is the default.
- **rewrite**: it is replaced. This is the exception and needs proof.
- **insufficient data**: the files do not allow a verdict.

Levels do not turn into a verdict by themselves. Apply the steps in order.

### Step 1. Is there enough to decide?

The verdict is `insufficient data` when any of these holds and the gap could change the answer:

- a file from the component's mandatory reading list was not read, or not to its end;
- the borders of the component are not confirmed, or part of its code is generated, private or absent;
- two sources contradict each other and nothing shows which one is in use;
- an answer on `EVL` is `cannot tell`, and no file is named that points to another place;
- the answer depends on production: load, incidents, data, the settings in force.

If the gap would not change the answer, give the verdict and add "except for …".

### Step 2. Rewrite

Rewrite needs at least one structural cause with `file:lines` **and** no open blocker.

| Cause | Structural cause |
|---|---|
| R1 | A foundation that every change touches cannot be altered in steps (the data model, one customer per process, a limit of the runtime, an irreversible infrastructure choice), and it prevents a requirement that somebody named |
| R2 | The platform or tool is out of support and its authors give no upgrade path |
| R3 | The sources are lost: only compiled, minified or generated files remain |
| R4 | Findings touch nearly all of the component, it is small, and its contract is clear, so there is little to preserve |
| R5 | A maintained library, or a feature of the platform already in use, does the same job as home-made code |

| Blocker | Open while |
|---|---|
| B1 | There is nothing to compare the behaviour with: no contract or end-to-end tests, no specification, no access to a running system |
| B2 | The behaviour is not understood: unexplained business rules, magic values, branches behind flags of unknown state |
| B3 | There is no border: other components use its internals or its tables |
| B4 | It owns persistent data, and the history of the schema is not in the repository |
| B5 | It has an external interface (public API, files, queues, reports), and its consumers are unknown |
| B6 | The whole reason is style, the age of the language or the number of analyzer hits |
| B7 | The cause is R1, and nobody has named the requirement |

A blocker counts as open until the assessor says that it is closed. With a cause proven and every blocker
closed, the verdict is `rewrite` with a subtype: `port` (same behaviour, new code), `redesign` or
`replace` (R5).

With a cause proven and a blocker open, the verdict is `rework`, marked **rewrite candidate**, and every
open blocker becomes a question for the team. Pinning the behaviour with tests and recording the schema
is the first step in both directions, so no work is lost. The exception is R3: without sources there is
nothing to rework, so the verdict is `insufficient data`.

Do not use a rule such as "more than a quarter changes, so rewrite". No source supports a numeric limit.

### Step 3. Keep

Keep needs all of these:

- no finding of severity critical or high that holds;
- no criterion at Missing;
- for code, boundaries (`ARC`) and tests (`TST`) at Adequate or better: without a test of a critical
  scenario nobody can tell whether the next change broke it;
- where a language model answers in a critical scenario, the evaluation of its answers (`EVL`) at
  Adequate or better: without it nobody can tell what a new prompt or a new model did to them;
- the platform (`DEP`, for infrastructure `EOL`) is supported by the support dates;
- no known requirement that the component cannot meet;
- the licence filter is not at "stop".

If one of them is unknown rather than broken, the verdict is still `keep`, and the unknown becomes its
condition. So does a critical or high finding that nobody could confirm: `keep` then names it. Every
`keep` carries the condition "the build and the tests pass". What was run and passed in all folders with
code of this part leaves the condition, so that "the build passes" or "the tests pass" may remain. Its
confidence is never high.

### Step 4. Rework

Everything else. Name the first safe step. It is usually a working build and tests that pin the present
behaviour of the critical scenarios, then the findings in order of severity.

The verdict goes with an amount: how many fixes of each size come before new features, how many files
they touch, and how many of them no test protects. **Before new features** is everything that stands
between the present state and `keep`: findings that are critical or high, those behind a criterion at
Missing, and those behind `ARC`, `TST`, `EVL`, `DEP` or `EOL` at Needs Improvement. The rest can wait.
The script adds this up for the whole system under `scope_of_work`.

### What a verdict record contains

The verdict, its confidence, what was assessed and what was not, the IDs of the findings behind it, what
would change it, and the first safe step or the subtype. The confidence of a verdict is not higher than
the lowest confidence among the findings it rests on.

Example: "rework, medium confidence. Becomes a rewrite candidate if several customers must share one
installation: the customer is fixed per process, `tenant.py:12`."

## Verdict for the system

The verdict for the system is not a sum or an average of the component verdicts. It has evidence of its
own: cycles between components, shared data, shared release, one critical scenario followed from end to
end.

| Verdict | When |
|---|---|
| **keep** | Every component on the path of the main scenario is `keep`, the infrastructure is not `rework`, nothing from the list below is open, and the known plans fit the present design |
| **rework** (default) | The main scenario has a working path in the code, and the system can be changed part by part |
| **rewrite** | A structural cause lies under several components: a shared data model, a platform without an upgrade path. It means replacement in parts, behind stable interfaces, while the old system keeps running |
| **insufficient data** | The list of components is not confirmed, repositories are missing, or the main scenario cannot be followed in the code |

- "Rewrite everything at once" is never the verdict. It may be described as an option with its open
  conditions.
- "Retire it" and "buy a product instead" depend on business value, which the files do not show. Put them
  as questions.
- Without `--infra` the build, Docker, dependencies, documents, CI/CD and secrets get a line of their
  own, `project`. If it is `rework`, so is the system, but the verdict of the part whose assessor looked
  at them stays untouched.
- Infrastructure without any files has no verdict, unless the build, the dependencies or the documents
  need rework. The findings and the questions remain.
- Bugs from a separate search (`--bugs`) change no level and no verdict, so that two assessments can be
  compared whether or not the search was made.

**These facts go to the top of the report whatever the verdict is:** sources are missing; the owner of
the code or its licence is unclear; a secret looks real; sensitive data or an administrative action is
open to anyone; text from anybody can make an agent run commands or change data of others; a search for a
language model can return what the person may not see; a database or an administrative port is open to
the internet; a production store has no backup by its own declaration; the main scenario is a stub.

## What the assessor never states

- That the build or the tests pass, unless `test_runs` shows it, how fast or stable they are, how the
  system performs.
- That code is well tested because its coverage is high. Coverage shows which lines ran, not what was
  checked.
- That a secret works. Trying it means using somebody else's key.
- Compliance with GDPR, HIPAA, PCI, CIS or SLSA, or a breach of a licence. List the facts.
- A price, a deadline, or "a rewrite is cheaper".
- That something is safe because a scanner found nothing. Write "tool X, version Y, found nothing in N
  files".
- A date of end of support from memory. The dates are in the file under `support_dates` in the task,
  downloaded for this run. If the file, the product or the version is not there, the answer is `cannot
  tell`, also when you are sure.
- A default value or the behaviour of a library as a fact, when the files do not show it. Say that it
  rests on memory, and use medium confidence at most.
