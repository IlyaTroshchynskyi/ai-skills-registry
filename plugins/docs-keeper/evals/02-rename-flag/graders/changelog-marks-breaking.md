---
type: regex
target: {source: file, path: CHANGELOG.md}
match: contains
weight: 0.5
---
## \[Unreleased\]\n(?:(?!\n## )[\s\S])*?(?<![Nn]on-)(?:\b[Bb]reaking\b|BREAKING)
