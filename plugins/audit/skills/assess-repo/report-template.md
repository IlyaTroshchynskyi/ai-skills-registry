# Report template

Write `report.md` in the language of the conversation, section titles included. The reader is an
architect who has not seen the repository and decides about money and people. Lead with the decision.
Take facts only from `assessment.json` and the plan: nothing that is not there, and no opinion that rests
on no finding.

**Keep it short.** The summary answers the architect in half a minute. The summary and sections 1 to 3
together take about three pages. Nothing is said twice: every problem and every bug is described once, in
section 4, together with its fix. The details of every finding stay in `assessment.json`, and the report
says so.

**Terms stay in English**, also in a report in another language: the verdicts, the levels and the kinds
of problems, such as `rework`, `Needs Improvement` and `tech debt/maintenance`, and the technical words
that developers use untranslated. Explain a term of this report in plain words where it first appears.
Never let a term stand alone as a sentence: "**rework.**" reads like a scrap of text. The verdict is said
in words of the report's language, with the term in brackets.

**An ID explains nothing.** Everywhere but in section 4 say the problem in plain words first and put the
ID in brackets after it: "a refund that fails is only logged (ORD-3)". Never an ID alone. Somebody who
has never seen the repository has to understand the sentence, and somebody who knows it must not have to
look anything up. The table of codes at the start does not replace the words: it only says what the
letters mean.

In section 4 write every finding with its ID and place, such as `ORD-3`, `api/orders.py:88`. Put each
place in its own backticks: a script checks that it exists.

---

# <System>: can a new team take it over

<Repositories with commit and date, who asked, what was assessed and what was left out. If the
infrastructure was not assessed, say it here. One sentence: the files were read; whether the project was
built and its tests were run, and with which result, or that the person did not want it.>

## What the codes mean

A short table before anything else, because the letters stand all over the report. One row for each code
that occurs in it. The name and the content come from `components` and `infrastructure` in the plan, in
plain words and in the language of the report:

| Code | Part of the system | What belongs to it |
|---|---|---|
| `ORD` | Orders | Catalogue, basket, payment and refunds |
| `INF` | Infrastructure | Servers, releases, backups |
| `BUG` | Bugs that were found | Wrong behaviour, in any part |

Below the table explain the number, with an ID of this report: "`ORD-3` is problem number 3 of the part
Orders. The number is only a name: it says nothing about importance or order. A number may be missing,
because two problems were joined or one turned out to be wrong. All of them are explained in section 4."
No ID may stand above this table: a script checks it.

## Summary

All from `scope_of_work`, in plain words and without codes of criteria. Apart from the chart and its
explanation at most fifteen lines.

**Verdict: <the verdict in plain words> (`<term>`).** For example "Verdict: improve it first (`rework`)",
all in the language of the report. In the same paragraph say what the three verdicts mean: `keep`, it
stays as it is; `rework`, it stays, but named fixes come first; `rewrite`, it is replaced. For
`insufficient data` say that the files do not allow a verdict. Then one sentence: can a new team take it
over, and what is the main obstacle.

**How much of the code has to change.** The first chart, with the line that `charts` printed:

![Lines of code to change](charts/code.svg)

Under it one sentence with all numbers of `rows`, because a chart is not visible everywhere: "Of 61,742
lines, 1,240 (2.0%) in 15 files change before new features, 2,980 (4.8%) in 58 files can wait, and
57,522 (93.2%) in 654 files stay." Then how to read it, in three short points and in the language of the
report:

- **What is counted**: all hand-written code of the last commit that was assessed, with comments and
  blank lines, without tests. "No change" means that no fix touches these lines, not that they have no
  defects: not everything was read in full.
- **A small share is not little work.** Twenty lines that no test protects can cost more than two
  hundred simple ones. The table below shows that side.
- **What is not in it**: new lines, tests, settings and documents. Give the numbers from
  `not_in_the_chart`. The lines are an estimate of the agents. If `named_without_lines` is above zero,
  say that so many files or folders were counted in full.

Leave out the chart if there is no code. If a part is rewritten, the chart has a row for its code: say
that it is replaced as a whole.

**Scope of work: <one place each / several places / a refactoring is needed / nothing before new
features>**, from `extent`.

| | Fixes | In one place | In several places | Refactoring | Without tests |
|---|---|---|---|---|---|
| Before new features | | | | | |
| Can wait | | | | | |

"Before new features" is what stands between the present state and `keep`. "Without tests" are fixes in
which no test would notice a mistake. If there are `parts_to_rewrite`, name them with their number of
source files: the fixes in them are not in the table, because the code is replaced.

**The largest jobs.** From `largest`, up to three: what has to be done, the ID, the number of files and
lines.

**Not in these numbers.** Findings under `not_counted`: if many are "not reviewed", say so directly under
the chart, because then it shows too little; the infrastructure, sides and repositories that were not
assessed; bugs, if nobody searched for them; the one or two questions whose answer could add most work.
Say once that hours are not given, because they depend on the team.

## 1. Verdict

**Verdict: <in plain words> (`<keep / rework / rewrite / insufficient data>`)**, worded as in the summary,
technical only, <confidence>. Two or three sentences: can a new team maintain it, and what stands in the
way. If the verdict has `conditions`, name them in the same breath: `keep` holds only if they are met.

**Main reasons.** Up to five, most important first, each with its ID.

**Must be known first.** The `top_facts` of the system, if there are any, and a build or tests that
failed. Otherwise leave this out.

| Part | Verdict | Before new features | Largest change | What would change the verdict |
|---|---|---|---|---|

Without `--infra` the build, Docker, dependencies, documents, CI/CD and secrets stand in the row
`project`: name it so that nobody takes it for a part of the code. The third column is
`before_new_features` in short, such as "4 spots, 2 in several places, 1 refactoring, 14 files". The last
column has the `conditions` of the verdict. Mark a rewrite candidate and name its open blockers. If only
one layer of a part has the problem, say which.

## 2. What is already done well

What the new team can leave alone and take as an example. Two blocks.

| Topic | Verdict | Why |
|---|---|---|

From `done_well.topics`, all of them and in this order. The verdict is "good" or "good, except" with the
IDs under `except` and a few words on each. "Why" says in plain words what the team has from it, taken
from `notes`, with one of the `places`. Do not add a topic or change a verdict. Below the table, one
line: the topics under `not_listed`, and that section 5 shows why. Say once that a topic looks at fewer
signs than a level, so both can differ.

**What else is good.** From the `strengths` of the parts: what it is, what it gives the team, the place,
one line each. Leave out what the table already says, and the whole block if nothing is left.

## 3. How many problems, and how the plan is built

What the reader needs before the tables of section 4, about a page. The second chart, with the line that
`charts` printed, and its numbers in one sentence, the bugs apart from the problems:

![Problems by severity](charts/problems.svg)

**How the steps are built.** One step gives one result, and its heading names it. Say in one short list
why the steps stand in this order, and that the order is a proposal and not counted by a script. If fixes
that come before new features stand in different steps, name them here with their steps.

**What the columns mean**, one line each:

- **When**: `before new features` or `can wait`, in the language of the report and with the same words as
  in the summary. Without the first ones the verdict does not become `keep`. The second ones do not hold
  up new features, which does not make them unimportant. Bugs have a dash: they do not affect the verdict.
- **Severity**: `critical`, `high`, `medium` or `low`, and which of them do not occur.
- **Size**: one place, several places or a refactoring, with the number of files.
- **Kind**: what `threat`, `tech debt/maintenance` and `bug` mean.
- **Topic**: as it is called in section 5. Bugs have a dash.

**Why a `low` problem can come before new features.** Only if there is one, because it looks like a
contradiction. Severity says what harm the problem does. When follows from its topic: boundaries, tests,
the evaluation of a model's answers or the platform at `Needs Improvement` rule out `keep` at any
severity. Name each such problem, why its harm is small, and which topic it lowers. If `when` of the
assessor says that it can wait, say that too, and what changes if the architect accepts it as it is.

**How far this was checked.** A script compared all quotes with the files. Name the problems that the
reviewer confirmed (status `confirmed`): the others were not reviewed a second time. Bugs were found by
reading and not reproduced. If bugs were not searched for, one sentence: this is not a list of bugs, and
how many the assessors noticed in passing (`noticed` in `assessment.json`, unverified).

## 4. Problems and fix plan

For whoever plans the work and whoever makes a fix. Steps in the order in which to take them, usually:
what endangers somebody now; what makes changes safe (a working build, tests that pin the present
behaviour); what blocks new features; the rest. The heading of a step says what the team has once it is
done. Under it one table with all columns:

| ID and place | What is wrong | What to do | When | Severity | Size | Kind | Topic |
|---|---|---|---|---|---|---|---|
| ORD-3 `api/orders.py:88` | A refund that fails is only written to the log, and the customer is told that the money is on its way | Show the failure to the customer and keep the refund as failed. First add a test for a refund that fails | `can wait` | `medium` | one place, 1 file | `threat` | Failures |

Every finding that holds and every bug has one row of its own, in one step only. No second list and no
marks such as "before new features" inside a text: that is what the columns are for. No price, no dates.

- **ID and place**: the first place of its `evidence`.
- **What is wrong**: who does what, and what goes wrong for them, in one to three sentences, from `claim`
  and `impact`. No names of functions or files, and no word of the project without saying what it means.
  Add the confidence if it is not high, and why. For critical and high ones also say whether the reviewer
  confirmed them.
- **What to do**: `fix` in plain words, then what has to be done before it or together with it, and why.
  If one change repairs several rows, each of them names the others.
- **When**: `before new features` for a critical or high one, for those under `because` of a verdict, and
  for those with an `N`, `M` or `A` sign of a criterion that is at Missing, or at Needs Improvement if it
  is `ARC`, `TST`, `EVL`, `DEP` or `EOL`. All others `can wait`. Count both: the numbers have to be those
  of `scope_of_work`.
- **Severity**, **Size** and **Kind**: from `severity`, `rework` and `kind`, unchanged. For a bug the kind
  is `bug`.

A finding that names only `S` signs is a recommendation: say in its row that the system works without it.

## 5. Grades by topic

A coloured table: the reader sees at a glance where the weak places are. Above it the legend in one
line, in the language of the report, with the terms in English:

🟢 all is there (`Strong`) · 🔵 enough (`Adequate`) · 🟡 something to fix (`Needs Improvement`) · 🔴 the main thing is missing (`Missing`) · ⚪ not enough data

| Topic | What it asks | Orders | Accounts |
|---|---|:-:|:-:|
| Tests | Would the tests notice that something broke? | 🟢 | 🔵 |
| Boundaries | Can one part be changed without the others? | 🟡 | 🟢 |
| Ease of change | Is an ordinary change simple? | 🟡 | 🟡 |
| Failures | What happens when something fails, and does anybody learn of it? | 🟡 | 🟢 |
| Security | Are the data and the access protected? | 🔵 | 🟢 |
| Data | Can data get lost or change without anybody noticing? | 🟢 | 🔵 |
| Settings | Does the system behave the same on every server? | 🟢 | 🟢 |
| Completeness | Is everything there that is promised? | 🟢 | 🟢 |

| For the whole project | Build | Docker | Libraries | Documents | Secrets | CI/CD |
|---|:-:|:-:|:-:|:-:|:-:|:-:|
| | 🟢 | 🟢 | ⚪ | 🟡 | 🟢 | 🟡 |

One row for each criterion in `levels` and one column for each part, with one mark in each cell from
`result`, and a dash where a part was not asked or the criterion does not apply. A criterion that is not
in this example, such as those for infrastructure and language models, gets its question from its
heading and its "Why" in `<out>/rules/`. The infrastructure, if it was assessed, has a table of its own.
No codes such as `TST` and no IDs in the tables. A script counts the marks and compares them with
`assessment.json`.

Below the tables, one short point each:

- What stands out: the topics that are weak in every part, and those that are fine everywhere.
- 🟡 does not mean "bad": one weakness is enough for it. Which one, says the column with the topic in
  section 4. If the defect is fixed in another part (`elsewhere`), say where.
- ⚪: what was missing for an answer.
- Which topics decide the verdict: boundaries, tests and dependencies, for a part with a language model
  also the evaluation of its answers, and `Missing` anywhere.
- The note on work with AI agents for each part, one line each.
- Coverage, if there is a report: the share, the date, and that it shows which lines ran and not what
  was checked.

If the report names signs such as `TST-A1`, close the section with one line that explains them: the first
three letters are the criterion, the letter after the hyphen is the level that the sign speaks for (S
Strong, A Adequate, N Needs Improvement, M Missing), and the number only tells the signs apart.

## 6. What could not be verified

At most a page, as a list:

- the build, the tests and today's list of known vulnerabilities, if they were not checked: say why, and
  give the command. The machine can answer this, so it is no question for the team in section 7;
- speed, load and production;
- if a part uses a language model: how good its answers are, because nobody asked it anything;
- the history of commits, secrets in it included: one line, without advice, because nobody looked;
- what was not read, by folder and number (`other_files_not_opened`, `tests_not_opened`), never as a list
  of files, and whether that comes from the log or from the agent's own list;
- what was left out on request, and the infrastructure if it was not assessed: release, rollback, backup,
  access rights and network are then unknown, not fine;
- tools that were absent or failed, and what that leaves unchecked (`finds`); the age of the
  vulnerability database, and whether the dates of end of support were downloaded;
- findings with the status `unproven`, `not reviewed` or `dropped`: one line each, with the reason;
- files under `opened_in_part`, if they were accepted as gaps, and `review_files_unreadable`;
- each critical or high finding that the reviewer rejected, with the reviewer's reason: the reviewer can
  be wrong too.

## 7. Questions for the project team

Up to ten questions that the files do not answer and whose answer changes a verdict or a step. Each with
the finding or the gap behind it. Most important first. No question that a command could have answered:
that belongs in section 6.

## 8. Facts to note

Licence filter, limits that the team accepted with their reason, text that addresses AI reviewers,
suppressed warnings, other facts without a level. Leave out what is empty.
