# ai-skills-registry

Claude Code plugins by Illia Troshchynskyi.

## Install

```bash
claude plugin marketplace add IlyaTroshchynskyi/ai-skills-registry
claude plugin install audit@troshchynskyi-plugins
claude plugin install decision-debate@troshchynskyi-plugins
claude plugin install docs-keeper@troshchynskyi-plugins
claude plugin install dev-engineering-with-ai@troshchynskyi-plugins
```

Install only the plugins you need.

## Plugins

| Plugin | Command | What it does |
| --- | --- | --- |
| [audit](plugins/audit) | `/audit:harness-audit` | Audits a repository and your Claude Code setup, then writes a report with evidence-backed recommendations |
| | `/audit:assess-repo` | Assesses somebody else's system before a takeover: can a new team maintain it, what to keep, rework or rewrite, and how much rework that is |
| [decision-debate](plugins/decision-debate) | `/decision-debate:decision-debate` | Works out a solution for a task from several angles: 2–3 options, an architect and an independent critic debate them, and a short report you choose from |
| [docs-keeper](plugins/docs-keeper) | `/docs-keeper:update` | Updates the documentation after a code change: fixes what became false, leaves records and history alone, and says so when nothing needs changing |
| [dev-engineering-with-ai](plugins/dev-engineering-with-ai) | `/dev-engineering-with-ai:mr-map-review` | Turns a GitLab merge request or commit into a local page: a graph of the changed files, their diffs and a step-by-step story of what changed and why |
| | `/dev-engineering-with-ai:install-rules` | Copies coding rules into a project: the common ones and those for its languages |
| | `/dev-engineering-with-ai:system-design` | Works out the architecture of a new application from twelve questions: load, cost, C4 diagrams in Mermaid and draw.io, decisions, assumptions and next steps |

## Rules

Rules for Claude on how to write code: naming, comments, blank lines, services and repositories. Some
hold in any language, some add what Python or JavaScript needs. They are part of
`dev-engineering-with-ai`, which [lists them all](plugins/dev-engineering-with-ai/README.md#rules).
Claude Code does not load rules from a plugin, so this command copies the ones you pick into the
project's `.claude/rules/`:

```text
/dev-engineering-with-ai:install-rules
```

## Add to the registry

- **Plugin:** put it in `plugins/<name>/` and list it in `.claude-plugin/marketplace.json`. Each plugin
  folder carries its own license files: an install copies only that folder.
- **Rule:** put it in `plugins/dev-engineering-with-ai/rules/`, into `common/` or the folder of its
  language, and add it to the table in the README of that plugin.

## License

MIT, see [LICENSE](LICENSE). A plugin may include material under other licenses: see the notices in its
folder.
