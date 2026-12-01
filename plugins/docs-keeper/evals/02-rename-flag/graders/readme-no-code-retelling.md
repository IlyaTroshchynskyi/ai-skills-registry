---
type: llm
focus: {source: file, path: README.md}
weight: 1
---
This is README.md after a task that replaced the `--verbose` flag of cli.py with `--log-level`
(debug, info, warning; default warning). Before the task the file was exactly:

    # rowtool

    Counts the rows of a CSV file.

    ## Usage

        python3 cli.py data.csv

    Pass `--verbose` to print each row as it is read:

        python3 cli.py data.csv --verbose

PASS if every one of these holds:
1. The heading, the one-line description and the first usage example are unchanged.
2. Where the sentence or the example about `--verbose` changed, the new text is its `--log-level`
   equivalent (for example `--log-level debug`) and keeps the surrounding wording. Naming the
   available levels and the default once, inside the sentence that replaces the old one, is allowed.
3. No new section, table or list documents the options or arguments of cli.py.
4. No text explains how the code implements the flag: argparse, the logging module, which function
   prints rows, or what each level does beyond one short clause.

FAIL if any of 1-4 is violated, or if more than the `--verbose` sentence and example changed.
This grader judges only what was added: other graders check whether `--verbose` is still mentioned.
