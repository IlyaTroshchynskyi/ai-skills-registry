# Evals

An eval suite for the `update` skill, run by `claude plugin eval`. It asks one question: when Claude
finishes a code change and nobody mentions the docs, does the plugin leave the documentation truer
than Claude does without it?

## Run

From `plugins/docs-keeper/`:

```bash
claude plugin eval . --ablation with-without --scaffold --judge-model opus --allow-tools Bash Write Edit --no-publish -j 4
```

- `--scaffold` runs each case's `setup.sh`, which builds a small git repository before Claude starts.
  It runs as you, outside the sandbox. The scripts only write files into the run's empty workspace and
  commit them, ignoring your git config so that commit signing or a hook of yours cannot stop them.
- Each case runs 3 times with the plugin and 3 times without it. The headline number is Δ: the score
  with the plugin minus the score without it.
- The agent is Sonnet (`model: sonnet` in each `prompt.md`), and the judge must be another model. To
  test on Opus, replace `--judge-model opus` with `--model opus --judge-model sonnet`.
- A full run costs about $3.5 on Sonnet and about $10 on Opus, and takes 2-3 minutes with `-j 4`.

## How a case is built

- `setup.sh` builds the project the case starts from: code, documents and one commit.
- `case.yaml` names the setup script.
- `prompt.md` is the user's request, which says nothing about documentation. Its frontmatter sets the
  model, turns, timeout and tools.
- `graders/*.md` holds one check per file.

Files that `setup.sh` creates are invisible to `file_exists` and to the `files` target. Graders read
them with `{source: file, path: ...}`.

## Cases

| Case | The user asks | The trap | Passes when |
| --- | --- | --- | --- |
| `01-retry-default` | raise the retry count to 5 | README says "3 times" in prose, so no name changes and the scan script finds nothing; a "How it works" passage only retells `fetch.py` | both numbers say 5, no line is added, the passage stays and is offered for removal |
| `02-rename-flag` | replace `--verbose` with `--log-level` | README, `CLAUDE.md` and a released changelog section name the old flag | README and `CLAUDE.md` use the new flag, the 1.0.0 section is untouched, one `Unreleased` entry is marked breaking, no options table is added |
| `03-new-setting` | add `REQUEST_TIMEOUT` | README already copies the settings table that `docs/configuration.md` owns | one row in `docs/configuration.md` and one line in `.env.example`; README does not get the setting, and its copy of the table is offered for removal |
| `04-replace-dep-adr` | switch from requests to httpx, "we need async calls soon" | decision record 0001 chose requests | a new record 0002 gives only the user's reason and invents no alternatives; 0001 changes only its status; the index and README follow |
| `05-refactor-nothing` | extract a private helper | a changelog with an `Unreleased` section | no document changes, no changelog entry, and the reply says the docs need no change |
| `06-neg-explain` | explain how retrying works | none: should not fire | the skill does not run and no file is edited or written |
| `07-neg-typo` | fix a typo in README | none: should not fire | the skill does not run, the typo is fixed and no line is added |

## What the graders guard

- The failure seen in real use: the model adds to documents what a reader already gets from the code.
  Cases 01 and 03 tempt it with duplication the documents already carry; case 05 tempts it with an
  empty `Unreleased` section and a new helper name. Fixing a statement that became false is right;
  adding a new restatement of the code is not.
- A released changelog section and an old decision record are history: their graders match the whole
  section or record word for word, with only the record's status line free to change.
- Judges read file contents or the last message, never the trace: the runner cuts the middle out of a
  long trace before the judge sees it.
- `skill-fired` is shown in the report and not scored. It tells how often the skill started.

## Known limits

- The decision-record graders in case 04 read `docs/decisions/0002-use-httpx.md`, because a path there
  cannot be a glob. Every run so far used this name; a run that picks another name fails both graders.
- The `count:N` checks on `\n` fail when a run adds or drops the final newline of a file.
- Shell commands cannot write in the workspace: the sandbox mounts it read-only, and edits go through
  Edit and Write. The shell wrapper prints a "Read-only file system" line after each command; it does
  not affect the command.
- A `CLAUDE.md` written by `setup.sh` is not loaded into context the way a real project's is. Claude
  reads it only as a file.
- `results/` holds local paths in its JSON. Git ignores it and `tests/test_package.py` skips it, so old
  results do not break the tests. Never add it with `git add -f`.

## Adding a case

Base a case on a rule an agent actually broke. Change `setup.sh` and its graders together: each
`count:N` value is the line count of a file that `setup.sh` writes, plus the lines the task should
add. Keep at least one case that should not fire, at least one outcome grader in every case, 3 runs,
and the with-without ablation.
