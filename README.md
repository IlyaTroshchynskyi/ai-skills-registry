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

## Rules

Plugins cannot ship rules, so copy a rule into the project that needs it, from a clone of this
repository:

```bash
mkdir -p .claude/rules
cp <clone>/rules/naming.md <clone>/rules/naming-python.md .claude/rules/
```

| Rule | Loads for | What it sets |
| --- | --- | --- |
| `comments.md` | Every file | No comments in code, with one exception |
| `naming.md` | Every file | Naming in any language |
| `naming-python.md` | `**/*.py` | How Python spells those names |
| `naming-js.md` | `**/*.{js,jsx,ts,tsx}` | How JavaScript and TypeScript spell those names |

The language files add to `naming.md`, so copy it with them. A copy does not update by itself: copy it
again after a change here. Do not symlink: a rule with `paths` does not load through a link that points
outside the project.

## Add to the registry

- **Plugin:** put it in `plugins/<name>/` and list it in `.claude-plugin/marketplace.json`. Each plugin
  folder carries its own license files: an install copies only that folder.
- **Rule:** put it in `rules/` and add it to the table above.

## License

MIT, see [LICENSE](LICENSE). A plugin may include material under other licenses: see the notices in its
folder.
