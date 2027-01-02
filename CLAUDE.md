# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repository is

A Claude Code plugin marketplace (`troshchynskyi-plugins`, defined in `.claude-plugin/marketplace.json`).
One plugin also ships rules, which its command copies into other projects' `.claude/rules/`. This
repository does not load them itself (it has no `.claude/`): they are a deliverable, like the skills.

There are four plugins:

- `plugins/audit/`: skill `harness-audit`, run as `/audit:harness-audit [areas]`, and skill
  `assess-repo`, run as `/audit:assess-repo <path>`.
- `plugins/decision-debate/`: skill `decision-debate`, run as `/decision-debate:decision-debate
  <question>`.
- `plugins/docs-keeper/`: skill `update`, run as `/docs-keeper:update [base ref]`, and started by
  Claude at the end of a task that changed code.
- `plugins/dev-engineering-with-ai/`: skill `mr-map-review`, run as
  `/dev-engineering-with-ai:mr-map-review <merge request or commit>`, and skill `install-rules`, run as
  `/dev-engineering-with-ai:install-rules [rules or groups]`, and skill `system-design`, run as
  `/dev-engineering-with-ai:system-design <what to build>`, all only by the user. It also holds the
  rules, in `rules/`. New skills for everyday development go here, not into a plugin per language.

Installing a plugin copies only its folder, so a plugin must be self-contained, license files included.

## Commands

From `plugins/audit/`:

```bash
python3 -B -m pytest tests -p no:cacheprovider
python3 -B -m pytest tests/test_skill_content.py::test_history_module -p no:cacheprovider
claude plugin validate . --strict
claude plugin validate ../.. --strict
```

From `plugins/decision-debate/`:

```bash
python3 -B -m pytest tests -p no:cacheprovider
claude plugin validate . --strict
```

From `plugins/docs-keeper/` and `plugins/dev-engineering-with-ai/`:

```bash
python3 -B -m pytest tests -p no:cacheprovider
claude plugin validate . --strict
```

`claude plugin validate ../.. --strict` validates the marketplace at the repository root. Python 3.10+,
no dependencies besides pytest. The page test of `mr-map-review` runs only where Chrome is installed.
`-B` and `-p no:cacheprovider` keep caches out of the plugin folders, which ship as is.

Release: bump `version` in the plugin's `.claude-plugin/plugin.json`; installed copies update only when
it changes.

## How the harness-audit skill is built

`plugins/audit/skills/harness-audit/` is prompt text the model follows at run time, plus helper
scripts.

- `SKILL.md` is the orchestrator: global rules (read-only, consent, evidence, the "Never recommend"
  list), the script table, the area table and 8 numbered steps. `disable-model-invocation: true`: only
  the user starts it.
- Area files: A–G (`instructions` … `docs`) live in `checklist.md`, with `docs-guide.md` for G; H–K live
  in `modules/` (`skills`, `mechanisms`, `history`, `design-before-code`). Check items have stable IDs
  (`A4`, `G12`, `CTX-C7`, `SK-03`, `HK-07`, `MCP-08`, …) that other files and tests refer to.
- `references/` is shared by all areas: `consent.md` (the single consent message at step 3, command
  timeouts), `subagents.md` (the "Area check" and "Recheck" prompts for steps 4 and 7; subagents do not
  inherit the skill's rules, so whatever they must obey goes into those prompts), `thresholds.md`
  (every numeric threshold, each with a source URL), `applicability.md`, `skill-sources.md`.
- `report-template.md` is the shape of `harness-audit-<YYYY-MM-DD>.md`, the only file the audit writes,
  in the audited repository's root.
- `scripts/*.py` are standalone stdlib-only CLIs, run by the skill as
  `python3 -I ${CLAUDE_SKILL_DIR}/scripts/<name>.py`. `-I` removes the script's directory from
  `sys.path`, so a script cannot import a sibling: keep each one a single file. Tests load them by path
  with `tests/helpers.py:load_script`.

The skill is written in English and tells the model to speak and write the report in the language of
the conversation.

## How the assess-repo skill is built

`plugins/audit/skills/assess-repo/` assesses somebody else's system before a takeover: can a new
team maintain it, and how much has to be redone first. Scripts count and check, agents read and judge,
and levels, sizes and verdicts follow from rules.

- `SKILL.md` is the orchestrator: 10 numbered steps from the inventory to the report. The agents are
  `code-assessor` (at most three, each a business function through all layers), `infra-assessor` with
  `--infra` (it also takes the build, Docker, dependencies, documents, CI/CD and secrets, which otherwise
  go to the first code assessor), one `independent-reviewer` for the claims that decide a verdict, and
  `bug-finder` with `--bugs`. A prompt holds only the path of a task file. Rubrics are never copied into
  prompts: agents read the copies that `scan_repo.py inventory` puts into the results folder, because
  files of a plugin need a permission of their own. `scan_repo.py verify` removes the copies.
- `references/rubric-code.md`, `rubric-infra.md` and `rubric-llm.md` hold the criteria. Each row
  `` | `ABC-N1` | … | `` is a sign: `scripts/assess/parts.py` reads the sign IDs from these tables, so a
  new row is enough to add one. `rubric-llm.md` goes only to parts with `"language_model": true` in the
  plan. `LANGUAGE_MODEL` in `scan/patterns.py` finds the files that raise the question.
- `references/verdict-rules.md` states the rules that the scripts carry out: levels and verdicts in
  `scripts/assess/verdicts.py`, sizes and the scope of work in `rework.py`, the lines of code to change
  in `diagram.py`, the charts and the colours of the grades in `charts.py`, who reviews what in
  `review.py`, which findings may be merged in `merging.py`, causes R1–R5 and blockers B1–B7 in
  `constants.py`. Change both together. The topics under "What is already done well" are the exception:
  `strengths.py` reads them from the table there. `assessor-guide.md` and `bug-guide.md` hold the result
  formats that the script checks. Agents make mistakes in types: read their files only through
  `scripts/assess/answers.py`.
- `README.md` of the skill says what each file does and where each criterion comes from. A change that
  contradicts a source needs a new one there.
- `scripts/` holds three commands, `scan_repo.py`, `assessment.py` and `run_tests.py`, which `SKILL.md`
  and `allowed-tools` name: keep these names. Each is a short command line over a package: `scan/`
  (inventory, git, coverage, analyzers), `assess/` (tasks, checks, review, levels, verdicts, report) and
  `common/` (what all three share). `python3 -I` leaves the script's folder out of `sys.path`, so each
  command puts that one folder back and turns off bytecode; nothing from the working folder or the
  assessed repository is imported. Keep each file under about 400 lines, and the imports between modules
  free of cycles.
- `scripts/scan/` runs analyzers with their own configuration and never installs any. Git is asked only
  through `ask_git` in `scan/git.py`, which hides the settings of the assessed repository, because they
  can start programs. A new tool is a row in `scan/tools.py`, a parser in `scan/parsers.py`, a row in
  `references/tools.md` and a run on the test repository. File names carry the name of the repository
  only when there are several.
- `scripts/run_tests.py` is the only script that runs code of the assessed project: its build, its
  tests, and the check of dependencies by a package manager. It stays out of `allowed-tools`, so that
  Claude Code asks each time. The containers it starts are in `common/services.py`. A new command for a
  language is a row under "Known vulnerabilities" in `references/tools.md`, with what it sends according
  to its documentation.
- `evals/assess-repo/` has a test repository with known defects and `score.py`. Its answer key must not
  reach the agents: run the skill from a copy of the plugin without `evals/`.

## How the decision-debate skill is built

`plugins/decision-debate/skills/decision-debate/SKILL.md` is the orchestrator: the main session routes
work between read-only role agents and is the only one that writes files: the report
`docs/solutions/NNNN-<slug>.md` and its working files next to it, in the target project. Any task gets
the full analysis, including one that looks simple. The report is short and at decision level (about
1200 words: the recommendation, 2–3 options, what is easy to miss, how it works); the full design stays
in the final proposal among the working files. Roles, each a subagent in `agents/`: researcher
(one per lens), architect (`SKETCH` and `LEAD` modes: proposal, detail, rebuttal), critic (`REVIEW`,
`LATER-ROUND`, `DEVILS-ADVOCATE`), verifier (one per round).

- `--profile lite|standard|deep` sets the cost: researcher budgets, option sketches, rounds and the
  devil's-advocate pass. It does not limit the lenses: the skill chooses them from the task in
  the brief, and the user edits them there. The profile table in `SKILL.md` and the one in `README.md`
  must agree on the agent runs besides researchers: a test compares them.

- `agents/decision-<role>.md` is the only copy of each role prompt: the frontmatter sets the agent's
  tools and model, the body is the role text. The skill sends agents only a Task block.
- `README.md` keeps the sources behind the design ("Why it works this way"). A change that contradicts
  one of them needs a new source there.

## How the docs-keeper skill is built

`plugins/docs-keeper/skills/update/SKILL.md` takes a finished code change and brings the documents in
line with it: 8 numbered steps from the scope of the diff to a short report. Unlike the other
skills, Claude may start it without the user, so its `description` carries the trigger.

- `scripts/scan_docs.py` is one stdlib-only file with two subcommands, run as
  `python3 -I ${CLAUDE_SKILL_DIR}/scripts/scan_docs.py`. `impact` picks the change and reports names
  that left the code and files that were removed or renamed, with every document line that still
  mentions them. `links` checks relative links, anchors and backticked paths, and finds orphans. It
  gives each document a kind (`living`, `instructions`, `generated`, `decision`, `changelog`,
  `archive`); `SKILL.md` names the same kinds and a test compares them.
- `references/docs-template.md` sits at the plugin root, not in the skill, because every skill of
  the plugin shares it: `SKILL.md` reaches it through `${CLAUDE_PLUGIN_ROOT}`. It is the one layout
  for any repository, with `CLAUDE.md` as the agent's entry file.
- `README.md` keeps the sources behind the design ("Why it works this way").
- `evals/` is a `claude plugin eval` suite for the skill; `evals/README.md` says how to run it and
  what each case checks.

## How the mr-map-review skill is built

`plugins/dev-engineering-with-ai/skills/mr-map-review/` turns a GitLab merge request or commit into one
HTML file in `~/walkthroughs/`. Everything that can be exact comes from scripts; the agent writes only
`source/map.json`: layers, roles, links, steps and where the merge request and its task disagree.

- `scripts/collect_change.py` reads GitLab through `glab api --method GET` and the change through git,
  and writes `source/changes.json`, `brief.md` and `full.diff`. Call git only through `run_git`, which sets
  `GIT_SETTINGS`, and pass diffs `DIFF_OPTIONS`: the user's git settings and `[id]` in a path change the
  output otherwise.
- `scripts/build_page.py` checks the map (`page/checks.py`), adds diffs, numbers, links and excerpts
  (`page/content.py`), computes coordinates (`page/layout.py`) and fills `assets/index.tmpl`. A changed
  file that is not on the graph stops the build.
- The page has no external files, and its content security policy forbids network requests.
  `tests/page_probe.js` presses its keys and drags its panel in Chrome.
- Every colour of the page is in the two palettes at the top of the template, light and dark. A test
  compares their names and the contrast of text.
- `page/highlight.py` marks the syntax while the page is built, because it can read whole files: a hunk may
  start inside a comment. A new language is a `Language` and its extensions there. Keep its patterns from
  scanning a long text again and again: a test feeds them strange files.
- The interface of the page is in English, every word of it in `assets/index.tmpl`. The texts of the story
  are in the user's language, so nothing in the scripts may expect one language.
- The template and two scripts are derived from Google's `repo-walkthrough` 1.0.0: keep their copyright
  headers and `THIRD_PARTY_NOTICES.md`.

## How the rules and the install-rules skill are built

Claude Code loads rules only from a project, not from a plugin. So
`plugins/dev-engineering-with-ai/rules/` holds the texts and the skill copies them.

- `rules/common/` holds in any language, `rules/<language>/` adds to it. A language rule is named
  `<common rule>-<language>.md`, and the script reads from the name what it adds to. Copies lie in one
  folder, so names are unique across groups.
- Whether a rule fits a project follows from its `paths` alone: `scripts/install_rules.py list` counts
  the files that match. A new language is a folder with rules that have `paths`, without a change in the
  script. `services` and `repositories` are common but name the extensions they load for: add the new
  ones there.
- `compile_glob` and `read_paths` have to answer as Claude Code does, or the skill gives wrong advice
  about rules that work. It reads patterns as `.gitignore` does, and case does not matter. The table in
  `tests/test_install_rules.py` was recorded on a live Claude Code with an `InstructionsLoaded` hook: for
  a new case record the answer, do not guess it.
- The script compares and replaces only the body of a rule. The frontmatter of a copy belongs to the
  project, which narrows `paths` to its own folders. Only a file without one gets that of the plugin.
- `copy` never overwrites. `replace` does, so it stays out of `allowed-tools` and Claude Code asks each
  time.
- The examples in the rules are neutral: a shop with orders, invoices and customers. A rule that comes
  from a project gets new examples first, and `tests/test_rules.py` keeps the old ones out.

## How the system-design skill is built

`plugins/dev-engineering-with-ai/skills/system-design/` leads from an idea to the documents of an
architecture.

- `references/system-design/questions.md` at the plugin root holds the thirty questions, because a later
  skill for interviews will share them. Twelve are marked `ask, N of 12`, the others `derive` or
  `propose`: step 3 of `SKILL.md` shows exactly those, and a test compares them.
- `design.json` in the target project is the only source: answers, the calculation sheet, prices, parts
  and links. `scripts/design.py` builds everything else from it, also the marked blocks of
  `architecture.md`. `assets/design.json` is the starting sheet, its `words` are a copy of
  `DEFAULT_WORDS` in `model/wording.py`.
- `model/sheet.py` evaluates formulas through `ast` with a short list of allowed nodes. Never use `eval`.
- Every number needs a source: `model/checks.py` refuses one without, and one that names an answer which
  is itself a guess. Do not loosen this.
- `build` overwrites only files with the line `GENERATED` from `model/wording.py`, by which `docs-keeper`
  knows them too. `diagrams/converted.json` holds the hashes of what was drawn: `design.py drawio` stops
  before a drawing that a person changed. Do not compare times of files, git does not keep them.
- `.drawio` files come from the converter of the official draw.io plugin. It is under the AGPL: call it
  where it lies, never copy it. `design.py drawio` stays out of `allowed-tools`, so that Claude Code
  asks.
- Diagrams are `flowchart` with C4 notation, not Mermaid's own C4 types: those draw lines through blocks.
  Context and containers use the layout `dagre` with wide gaps, the deployment does not: draw.io stacks
  nested places with it. After a change look at a picture, in draw.io and in plain Mermaid.
- Numbers inside sentences of `architecture.md` and of the decisions are marks such as
  `<!-- =monthly_cost --><!-- / -->`, which `build` fills. `check` cannot judge the rest of the prose.
- `DECISION_HEADINGS` are those of the decision format of `docs-keeper`: a test compares them.
- `scripts/prices.py` sends only the service and the region. For Azure it always reads the rows of the
  region `Global` too: licences stand there.
- `tests/photo_service.json` is a worked example whose results the tests know.

## Tests are a contract on the prose

`plugins/audit/tests/test_skill_content.py` asserts that exact phrases appear inside specific
sections of the markdown, found by splitting on headings (`## Rules`, `## Steps`, `### Install`), step
markers (`4. **`) and item markers (`**G5.`). Whitespace is collapsed first, so rewrapping is safe;
rewording a phrase, renaming a heading or renumbering a step is not. Many tests also assert that removed
wording stays gone. When a change is intended, update the assertion in the same change.

Cross-file contracts:

- `MIN_STARS` and `MAX_DAYS_SINCE_PUSH` in `scripts/find_skill_candidates.py` are restated in
  `references/skill-sources.md` and `references/thresholds.md`: change all three together.
- Documentation thresholds are numbers in `references/thresholds.md` only, never in `checklist.md`,
  `docs-guide.md` or the report template.
- Every `modules/…`, `references/…` and `scripts/…` path in backticks in `SKILL.md` must exist.
- The Layout table, the domain page format and the decision (ADR) format in
  `plugins/docs-keeper/references/docs-template.md` are copied into sections 2 and 4 of
  `plugins/audit/skills/harness-audit/docs-guide.md`, so both plugins recommend one layout and one
  ADR: change both together. A test of the audit plugin compares them.

`plugins/audit/tests/test_package.py` guards what gets published, for that plugin and the
repository root:

- No Cyrillic in shipped text (plugin `.md`/`.py`/`.json`, root `README.md`, `marketplace.json`).
  Exceptions: the `WHEN_RE`, `PERSON_RE`, `TOC_RE` regexes in `check_skills.py`, which recognise
  Russian-language skills in audited projects, and fixtures in `tests/test_check_skills.py`.
- A `PRIVATE` regex rejects names of the author's private projects, local paths and email in shipped
  files and tests: do not bring examples from other projects into the skill.
- The root and plugin `LICENSE` files are identical; both READMEs keep the install commands. Tables in
  `skill-sources.md` are adapted from Apache-2.0 material, so `THIRD_PARTY_NOTICES.md` and
  `LICENSES/Apache-2.0.txt` stay.

Markdown prose wraps at 105 columns; tables and frontmatter do not wrap.

## Adding to the registry

- Plugin: `plugins/<name>/` with its own `.claude-plugin/plugin.json` and license files, listed in
  `.claude-plugin/marketplace.json` and the root README, with no `marketplace.json` of its own. A test in
  the audit plugin fails when a folder in `plugins/` is missing from the marketplace. Give the plugin its
  own `tests/test_package.py` for its manifests, language and privacy, as the other plugins do: the
  `PRIVATE` regex is copied in each, so change all copies together. A new name for a plugin needs
  an entry under `renames` in `marketplace.json`, which moves installed copies. Old entries stay there.
- Rule: a file in `plugins/dev-engineering-with-ai/rules/<group>/` plus a row in the table of that
  plugin's README. Bump the plugin's version: that is how people get the new text.
