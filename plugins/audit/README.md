# audit

A Claude Code plugin with two skills. Both read a repository and write a report in which every statement
rests on evidence.

- **`harness-audit`** checks a repository and your personal Claude Code setup, and recommends changes:
  instructions, verification commands, documentation, skills, rules, hooks, subagents and MCP.
- **`assess-repo`** assesses somebody else's repository before a takeover: what to keep, rework or
  rewrite, in code and infrastructure. See [Assess a repository](#assess-a-repository).

The audit works for any project, including one you did not write. Its main goal is relevance: every
recommendation rests on a file, a command output or your own session history, and comes with a
ready-made change.

## Install

```bash
claude plugin marketplace add IlyaTroshchynskyi/ai-skills-registry
claude plugin install audit@troshchynskyi-plugins
```

Requires Python 3.10 or later and git.

Until version 0.4.0 the plugin was called `harness-audit`. An installed copy moves to the new name when
the marketplace is updated with `claude plugin marketplace update troshchynskyi-plugins`. The command
`/harness-audit:audit` is now `/audit:harness-audit`.

## Audit a harness

Start Claude Code in the root of the project and run:

```text
/audit:harness-audit
```

With no arguments it checks every area, which is expensive. Start with a few:

```text
/audit:harness-audit instructions skills mechanisms
```

| Area | What it checks |
| --- | --- |
| `instructions` | `CLAUDE.md`, `AGENTS.md`, rules: size, links, facts, contradictions |
| `spec` | Whether the agent can find specs and verify acceptance criteria |
| `verification` | One command to verify everything, tests, CI parity |
| `review` | Whether review is independent and part of the Definition of Done |
| `environment` | Reproducibility, secrets, parallel work |
| `hygiene` | Clutter and unused harness |
| `docs` | Documentation structure, duplicates, staleness, ADRs, glossary, PR template |
| `skills` | Which skills to improve, create, install or disable |
| `mechanisms` | Hooks, permissions, subagents, MCP, plugins |
| `history` | Built-in diagnostics and your session history |
| `design` | How you discuss decisions with the agent before code |

What it does and does not touch:

- It only reads. The one file it writes is the report, `harness-audit-<date>.md`, in the repository
  root. It never edits your harness, installs packages or commits.
- It asks first, in one message, before anything expensive, personal or executable: reading session
  data, running project commands, using the network.
- With consent to network, only general search words and names of public repositories leave your
  machine. They go to skills.sh and the GitHub API.
- The report contains data about your personal setup and sessions. Review the items labeled "personal"
  before sharing it. Do not commit it.

## Assess a repository

```text
/audit:assess-repo <repository> [<repository> …] [--infra] [--bugs] [--run-tests] [--out <folder>]
```

It answers whether a new team can maintain the system, what has to be redone first and how much work that
is: a few lines in one place, changes in several files, or a refactoring. Repositories that form one
system go into one run and one report.

1. It lists the files and shows you a plan: the parts, what is read in full and what is only searched. It
   asks what to assess, for example everything or only the backend. Nothing starts before you agree.
2. A script runs the analyzers you have installed, once and offline. An absent tool is a line in the
   report: the skill never installs anything. [tools.md](skills/assess-repo/references/tools.md) lists
   them.
3. Up to three agents read the code in parallel, each a business function through all its layers. The
   first one also looks at the build, Docker, dependencies, documents, CI/CD and secrets in files. They
   answer the signs of the [code rubric](skills/assess-repo/references/rubric-code.md) and the
   [infrastructure rubric](skills/assess-repo/references/rubric-infra.md). A part that uses a language
   model, such as a chat, an agent or a RAG system, also gets the
   [rubric for language models](skills/assess-repo/references/rubric-llm.md): calls and answers, prompts,
   evaluation of answers, tools of agents, search. No option is needed, and the plan says which parts.
4. A script checks every quote and which files were really opened. One independent reviewer sees only the
   claims on which a verdict rests, with their places, and confirms or rejects them.
5. Levels, sizes and verdicts follow from [fixed rules](skills/assess-repo/references/verdict-rules.md).
   The report opens with a table of the codes it uses and a summary: the verdict and the scope of work,
   that is a chart with the lines of code that have to change, and how many fixes come before new
   features and of which size. Then come the reasons, what is already done well, the problems with their
   fixes as one plan in steps, a coloured table of grades by topic, what was not checked, and questions
   for the team.

| Option | What it adds |
| --- | --- |
| `--infra` | One more agent that assesses infrastructure code, environments, access rights, release and rollback, backup and monitoring. Without it the report says that they were not assessed |
| `--bugs` | One more agent that looks for wrong behaviour in the critical scenarios. Its list is separate and changes no verdict. Without it the report has only tech debt that hinders maintenance and what threatens data, money or access |
| `--run-tests` | Builds the project and runs its tests, after you agreed to the exact commands, in a copy of the repository without your credentials and without files that are not committed. The skill offers this in every plan. A database that the tests need gets a container and a free port of its own, and both are gone after the run. With a container the network is open for the build and the tests, without one it is blocked where the system allows it. **This runs code of the project on your machine**, and the copy is no sandbox: use it for projects you trust. Dependencies and images must already be there; the folders with packages, such as `~/.m2`, are the real ones, and the tests can write there |
| `--out <folder>` | Another place for the results: a new or an empty folder |

Good to know:

- **It does not build the project and runs nothing of it** unless you agree to it in the plan. It reads a
  ready-made report of test coverage if there is one (`coverage-summary.json`, `lcov.info`, Cobertura,
  JaCoCo). It says nothing about speed or load.
- It never asks the language model of a project anything, so it does not say how good the answers are,
  only whether the team can find out. If nothing evaluates the answers in a critical scenario, the part
  does not get `keep`.
- The results go to `repo-assessment-<date>/` in the first repository, unless you name another folder.
  Nothing else there changes, and the skill checks that at the end. The folder lists weak places of the
  system: read it before you share or commit it.
- It assesses the files of the last commit and does not read the git history. Files that git ignores or
  does not know are left out. A secret that was removed in an earlier commit is not found.
- Your source code goes to the model that Claude Code uses, as in any session, and nowhere else. Without
  asking, the skill downloads only a public table of support dates from
  [endoflife.date](https://endoflife.date), the same for every project. In the plan it offers to check
  the dependencies against today's list of known vulnerabilities, for example with a fresh database for
  trivy or with `npm audit`, and says what would leave your machine.
- Agents work in the background, and Claude Code may ask you again before it runs the scripts of the
  skill. For a run without a person, allow two of them in advance: `--permission-mode acceptEdits
  --allowedTools 'Bash(python3 -I "<skill>/scripts/scan_repo.py" *)' 'Bash(python3 -I
  "<skill>/scripts/assessment.py" *)'`. Replace `<skill>` with the full path of the folder
  `skills/assess-repo` of the installed plugin. Never put a `*` before the name of the script: it matches
  any text, so a script of the assessed project would be allowed too. Do not allow `run_tests.py` in
  advance.
- Start Claude in the assessed repository, and add the others with `--add-dir`. Otherwise you will be
  asked to allow reading them. Claude Code may then load the `CLAUDE.md` of that repository; the skill
  treats it as material.
- The borders between levels are a proposal and have not been validated. The skill helps an architect and
  does not replace one. [Its README](skills/assess-repo/README.md) says where the criteria come from.

Both skills speak and write the report in the language of your conversation.

## Develop

From this folder:

```bash
python3 -B -m pytest tests -p no:cacheprovider
claude plugin validate . --strict
claude plugin validate ../.. --strict
```

The second validation checks the marketplace in the repository root. `evals/assess-repo/` has a test
repository with known defects for `assess-repo`.

Bump `version` in `.claude-plugin/plugin.json` for each release: installed copies update only when it
changes.

## License

MIT, see [LICENSE](LICENSE). The tables adapted from `claude-automation-recommender` remain under the
Apache License 2.0, see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
