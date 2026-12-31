# Third-party notices

The skill `mr-map-review` is derived from the `repo-walkthrough` skill, version 1.0.0, Copyright 2026
Google LLC, licensed under the Apache License 2.0. The skill is distributed under the same license: see
[skills/mr-map-review/LICENSE](skills/mr-map-review/LICENSE).

| File | What it comes from | What was changed |
| --- | --- | --- |
| `skills/mr-map-review/assets/index.tmpl` | `assets/index.tmpl` | Audio, speech, playback, video mode and web fonts removed. GitLab links, blocks with several files, the comparison with the task, the step scale, the panel of adjustable width, the light theme and syntax colours added |
| `skills/mr-map-review/scripts/page/checks.py` | `validateWalkthroughData` in `scripts/build_walkthrough.mjs` | Rewritten in Python for a new input format. Checks of narration removed, a check that every changed file is on the graph added |
| `skills/mr-map-review/scripts/page/layout.py` | the coordinate grid in `references/data-schema.md` | The script computes the coordinates that the author used to write by hand |

The rest of the plugin is under the MIT license: see [LICENSE](LICENSE).
