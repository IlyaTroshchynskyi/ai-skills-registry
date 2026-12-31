# The format of `source/map.json`

Plain JSON. The script adds coordinates, colours, links, numbers, diffs and the mark "not changed". The
texts of a real map are in the user's language.

```json
{
  "title": "one letter for one refund",
  "layers": [
    {
      "name": "Entry",
      "blocks": [
        {
          "id": "routes",
          "path": "src/refunds/routes.ts",
          "lines": "18-31",
          "sub": "Takes the refund request",
          "role": "Passes the order number to the service. Nothing here tells a repeated request from the first."
        }
      ]
    },
    {
      "name": "Refunds",
      "blocks": [
        {
          "id": "service",
          "path": "src/refunds/service.ts",
          "sub": "Decides on the letter",
          "role": "The letter used to go out on every call. Now the service first looks at `notified_at`."
        }
      ]
    },
    {
      "name": "Checks and the rest",
      "blocks": [
        {
          "id": "tests",
          "label": "Refund tests",
          "paths": ["test/refunds/service.test.ts", "test/refunds/factories.ts"],
          "sub": "The repeated request",
          "role": "A new scenario: the second request for the same order sends no letter."
        }
      ]
    }
  ],
  "edges": [
    {
      "from": "routes",
      "to": "service",
      "label": "refundOrder",
      "detail": "Passes the order number. A repeated request comes here as well."
    },
    {
      "from": "tests",
      "to": "service",
      "label": "checks",
      "detail": "Calls the service twice and counts the letters."
    }
  ],
  "mismatches": [
    {
      "text": "The task asks to log repeated requests. The code does not.",
      "path": "src/refunds/service.ts",
      "line": 42
    }
  ],
  "steps": [
    {
      "title": "The point: one letter for one refund",
      "text": "A repeated request used to send a second letter. Now `service.ts` remembers the first one.",
      "blocks": ["service", "routes"]
    }
  ]
}
```

## Fields

- **`title`**: the point of the change in a few words, without its number. The script adds the number.
- **`layers`**: 3 to 6 layers, from top to bottom along the path of the request or the data. A name of up
  to 18 characters that says what the layer does: "Entry", "Parser and services", "Database",
  "Documents". Layers are roles in this change, not folders.
- **A block**:
  - `id`: a short name for edges and steps.
  - `path` is one file. `paths` together with `label` is a block of several changed files.
  - `sub`: up to 30 characters, what the file does in this change. A long one is cut on the graph.
  - `role`: 1-3 sentences on what changed and how it is connected with its neighbours.
  - `lines`: only for a file that did not change. Which lines of the new version to show, 60 at most.
- **`edges`**: who calls whom or passes data to whom. `label` is up to 20 characters, best the name of a
  function or an action. `detail` is one sentence. Do not draw every import: draw the connections without
  which the story is unclear. One edge per pair of blocks: a call and its answer are one edge.
- **`mismatches`**: where the change and its task disagree, the most important first, 1-2 sentences each.
  Each one has a place in the code: `path` and the number `line` in the new version. If something is
  missing, give the place where it should have been. No mismatches is an empty list `[]`. Without a task
  the field is not needed. If you give it, the page calls them mismatches with the description.
- **`steps`**: 4 to 8 steps, fewer for a very small change. `text` is 2-4 sentences. `blocks` are the
  files of this step, usually 1-5. They all light up at once, and the card opens for the first one. The
  edges between them light up by themselves.

`` `code` `` and `**bold**` work in `title`, `role`, `detail`, `text` and in the mismatches.

## Every file is on the graph

Every file of the diff has to stand in exactly one block, including tests, documents, settings and lock
files. The graph holds 18 blocks. If there are more files, give separate blocks to those the story cannot
do without, and gather the others by meaning: "Report tests", "Styles", "Dependencies". One block "Other"
with 30 files explains nothing: say in `role` what its files have in common.

Up to 4 blocks in a layer read best. With more, the script adds a second row to the layer.
