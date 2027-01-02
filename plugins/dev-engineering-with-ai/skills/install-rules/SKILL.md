---
name: install-rules
description: Copies the rules of this plugin into the .claude/rules folder of the current project and updates the copies - naming, comments, blank lines, services and repositories for any language, and the additions for Python and JavaScript. Proposes the rules that fit the files of the project and asks before it writes. Not for writing a new rule.
disable-model-invocation: true
argument-hint: '[rules or groups, such as: common python services]'
compatibility: Python 3.10 or later
allowed-tools: Bash(python3 -I ${CLAUDE_SKILL_DIR}/scripts/install_rules.py list) Bash(python3 -I ${CLAUDE_SKILL_DIR}/scripts/install_rules.py show *) Bash(python3 -I ${CLAUDE_SKILL_DIR}/scripts/install_rules.py diff *) Bash(python3 -I ${CLAUDE_SKILL_DIR}/scripts/install_rules.py copy *)
---

# Install rules

Claude Code does not load rules from a plugin, only from the project. So the plugin keeps the texts, and
this skill copies them into the project's `.claude/rules/`, where git gives them to the whole team.

A rule in a project changes how every later session writes code there. That is why the user picks the
rules, and why a file that is already there is never overwritten without a yes.

Write to the user in their language. The files stay in English.

## Steps

### 1. Look at the project

```bash
python3 -I ${CLAUDE_SKILL_DIR}/scripts/install_rules.py list
```

For each rule the script prints its state in the project and when it would load there:

- `new` - the project does not have it;
- `same` - the copy has the plugin's text;
- `differs` - the plugin has changed since, or the project has edited its copy, or it has a file of its
  own under the same name.

A rule that lies in several places of `.claude/rules/` has an entry for each. The rules go to the root of
the repository, also when the command runs in a folder inside it: the first line names that root.

### 2. Agree on the rules

- **The user named rules or groups:** take those. New ones need no further question.
- **The user named nothing:** propose the new rules that load in every session and those that load for
  files of this project. Leave out a rule that loads for no file, and say so in one line. Show a short
  table: the rule, what it sets, when it loads. Then ask which to copy and wait for the answer.

Before copying, check the list for three problems, and ask about the ones you find:

- **The project already has a rule on the same topic under another name**, such as `no-comments.md`
  beside `comments`. Read both, the plugin's with `show`. Two rules on one topic load together and may
  contradict each other, so recommend which one to keep. Do not delete the project's file yourself.
- **A folder inside the project has a rule on the same topic**, as a package of a monorepo may. The list
  names such files at the end. For files of that folder both rules load, so ask which one should stay.
- **A rule would load where it does not belong.** `services` and `repositories` are about a backend, but
  `services/` in a frontend matches too. Look at the folders in the list and propose narrower `paths`.

```bash
python3 -I ${CLAUDE_SKILL_DIR}/scripts/install_rules.py show <rules>
```

### 3. Copy

```bash
python3 -I ${CLAUDE_SKILL_DIR}/scripts/install_rules.py copy <rules or groups>
```

A language rule adds to a common one: take `naming` with `naming-python` or `naming-js`. If the user
agreed to narrower `paths`, change them in the copy now: later updates keep the frontmatter of the copy.

### 4. Update the copies that differ

Skip this step when nothing differs, or when the user asked only for other rules.

```bash
python3 -I ${CLAUDE_SKILL_DIR}/scripts/install_rules.py diff <rules>
```

Say for each rule in a sentence or two what would change, and above all what the project's copy says that
would be lost: examples from its own code are usually worth more than the general ones. If the diff adds
`paths`, say that the rule would load only for those files. Recommend one side and ask. Only after a yes,
and only for those rules:

```bash
python3 -I ${CLAUDE_SKILL_DIR}/scripts/install_rules.py replace <rules>
```

A rule that lies in several places is left alone, because its files may differ on purpose. Ask which of
them to change and edit those by hand.

### 5. Report

Name the files you wrote and the ones you left alone, each with the reason. Add that a rule without
`paths` loads from the next session on, and that the team gets the rules once the files are committed. Do
not commit them yourself.
