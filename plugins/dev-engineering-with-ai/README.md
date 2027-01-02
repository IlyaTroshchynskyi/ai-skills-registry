# dev-engineering-with-ai

A Claude Code plugin with skills and rules for everyday development work.

| Skill | Command | What it does |
| --- | --- | --- |
| [mr-map-review](skills/mr-map-review) | `/dev-engineering-with-ai:mr-map-review` | Turns a GitLab merge request or commit into a local page that explains it |
| [install-rules](skills/install-rules) | `/dev-engineering-with-ai:install-rules` | Copies the [rules](#rules) you pick into a project and updates the copies |

## Install

```bash
claude plugin marketplace add IlyaTroshchynskyi/ai-skills-registry
claude plugin install dev-engineering-with-ai@troshchynskyi-plugins
```

## Rules

Rules say how Claude writes code in a project. Claude Code loads them only from the project's own
`.claude/rules/`, never from a plugin, so this plugin keeps the texts and `install-rules` copies them.
Once the copies are committed, they work for the whole team, also for people without this plugin.

| Rule | Group | Loads for | What it sets |
| --- | --- | --- | --- |
| `blank-lines` | common | Every session | Blank lines between the steps of a function |
| `comments` | common | Every session | No comments in code, with one exception |
| `naming` | common | Every session | Naming in any language |
| `repositories` | common | Files of repositories and services | Where a database query goes: one repository per aggregate |
| `services` | common | Files of services | Where business logic goes: one service per use case |
| `naming-js` | js | `**/*.{js,jsx,ts,tsx}` | How JavaScript and TypeScript spell those names |
| `naming-python` | python | `**/*.py` | How Python spells those names |

`common` holds in any language, the other groups add to it. `repositories` and `services` are for a
backend with these layers and load for JavaScript, TypeScript and Python files.

### Use

Run it from the folder of the project:

```text
/dev-engineering-with-ai:install-rules
/dev-engineering-with-ai:install-rules common python
/dev-engineering-with-ai:install-rules services repositories
```

Without names it looks at the files of the project, proposes the rules that fit and asks which to copy.
The rules go to the root of the repository, also when you run it in a folder inside.
Only you start it: Claude never does by itself.

A copy does not update by itself: run the command again after an update of the plugin. Where your copy
differs, you see the difference and decide for each rule. The `paths` of a copy are yours, and an update
keeps them: narrow them when a rule loads for files it is not about, such as `services/` in a frontend.
A file without `paths` gets those of the plugin.

Do not link the rules instead of copying them: a rule with `paths` does not load through a link that
points outside the project.

## mr-map-review

For a developer who has to understand somebody else's change before reading its diff. The page shows:

- a graph of every changed file, in layers, with the calls and data that connect them;
- a card for each file: its role in this change, the diff, the line counts and a link to GitLab;
- a story in 4–8 steps: what changed in behaviour and why. A step lights up all its files at once;
- where the merge request and its task disagree, with a link to the place in the code.

It is not a code review and does not look for bugs: the map helps you to get ready for a review.

### Use

Run it from the folder of the project:

```text
/dev-engineering-with-ai:mr-map-review 269
/dev-engineering-with-ai:mr-map-review 269 in Russian
/dev-engineering-with-ai:mr-map-review https://gitlab.example.com/group/project/-/merge_requests/269
/dev-engineering-with-ai:mr-map-review e4fe3193
```

The buttons and labels of the page are in English. The story is in the language you name after the change,
or else in the one you use with Claude. With neither, as in a new session, it is in English.

Only you start the skill, with this command. Claude never starts it by itself.

Requires Python 3.10 or later, git and [glab](https://gitlab.com/gitlab-org/cli) signed in to your
GitLab. In a clone of a fork `glab` asks about the project in `upstream`, and commits are fetched from
the same remote.

### On the page

`←` and `→`, the buttons or a click on the scale switch the steps. Click a block or an arrow for its
card, `Esc` goes back to the step. The wheel zooms the graph, dragging moves it. Drag the edge of the
right panel to make the code wider, a double click restores the usual width. The button in the header
switches between the light and the dark theme. The page remembers the width and the theme. Code is
coloured by its language. Minified files and unknown languages stay plain.

### Result

`~/walkthroughs/mr-<number>/index.html`, or `~/walkthroughs/<short hash>/` for a commit. A folder that
exists is never overwritten: the next one gets a suffix. The page is one file, opens from the disk and
cannot make network requests: its content security policy forbids them.

`source/` next to the page holds what it was built from: the description of the merge request and its
task, the diff, and `map.json` with the texts. To correct a text, change `map.json` and build again. If
git has removed the fetched commits since then, the script says how to collect them anew.

```bash
python3 -I <plugin>/skills/mr-map-review/scripts/build_page.py ~/walkthroughs/mr-269
```

### What it does not do

- It only reads GitLab. No comments, no edits, no branch: a commit that is missing locally is fetched
  without creating one.
- It does not run the project and does not read `.env` files, such as `.env.local` or `prod.env`. Their
  changes show as numbers only.
- The scripts take files, numbers, diffs and links from git, and the build stops when a changed file is
  missing from the graph. The texts are written by Claude: check a statement you are going to rely on.

## Layout

```text
skills/mr-map-review/
  SKILL.md                    the steps
  references/map-format.md    the format of map.json
  assets/index.tmpl           the page
  scripts/collect_change.py   reads the change from GitLab and git
  scripts/build_page.py       checks map.json and builds the page
skills/install-rules/
  SKILL.md                    the steps
  scripts/install_rules.py    lists, shows, compares and copies the rules
rules/
  common/                     rules for any language
  js/, python/                what a language adds to them
```

## Tests

```bash
python3 -B -m pytest tests -p no:cacheprovider
```

They need git. The page is checked in Chrome when it is installed.

## License

The plugin is under the MIT license, see [LICENSE](LICENSE). The skill `mr-map-review` is derived from
Google's `repo-walkthrough` and stays under Apache-2.0: see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
