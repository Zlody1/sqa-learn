# Task file format

Version 1. This is the specification for tools that make tasks, such as the past paper parsers. The
models in [`backend/app/tasks.py`](../backend/app/tasks.py) enforce it, and
[`task-format.schema.json`](task-format.schema.json) is the JSON Schema of `task.json`.

## The file

A task is one zip file with:

- `task.json`, in UTF-8, at the top level;
- every media file that a block in `task.json` shows, at the path the block gives.

The zip is internal: tools write it and only the backend reads it.

A file is rejected if:

- `task.json` is missing or breaks a rule on this page;
- a listed media file is missing, or the zip has a file or folder entry that no block lists;
- a path leads outside the zip, or two entries have the same name;
- a media file's content doesn't match its extension;
- it is encrypted, or compressed with anything but Deflate (uncompressed is fine).

| Limit | Value |
|---|---|
| Files in the zip, with `task.json` | 50 |
| Size, both zipped and unpacked | 20 MiB |
| Size of `task.json` | 1 MiB |
| Media types | PNG (`.png`), JPEG (`.jpg`), WebP (`.webp`) |

## Making and checking files

Run these in `backend/`. To make a task file, put `task.json` and its media in a folder:

```sh
uv run python -m app.task_tool assemble <folder> <file>.zip
uv run python -m app.task_tool check <file>.zip
uv run python -m app.task_tool schema > ../docs/task-format.schema.json
```

`assemble` sets `modified`, so it can be left out of the folder's `task.json`. To change a task, unpack
it into an empty folder, edit it, and assemble it over the old zip. If nothing changed, the old
`modified` is kept.

A tool in another language can write the zip itself, following this page. Passing the JSON Schema
isn't enough: rules that compare several fields, such as answers matching parts, are only checked by
the backend, so run `check` on the result.

## `task.json`

Fields that aren't on this page are rejected. "Text" can't be blank, and **LaTeX text** can also have
inline LaTeX between dollar signs; write a literal dollar as `\$` (in JSON, `"\\$"`). A **slug** has
lowercase letters, digits and single hyphens, such as `pond-bridge`.

| Field | Type | Required | Meaning and allowed values |
|---|---|---|---|
| `format_version` | integer | yes | `1` |
| `id` | slug, up to 100 | yes | Identifies the task and is part of its address. Unique, and never changed |
| `title` | text, up to 200 | yes | Shown above the task |
| `subject` | text, up to 100 | yes | The official subject name, always spelled the same, such as `Mathematics` |
| `level` | string | yes | `National 3`, `National 4`, `National 5`, `Higher` or `Advanced Higher` |
| `topics` | list of 1-20 texts, up to 100 each | yes | What it practises, such as `Trigonometry`. No repeats |
| `year` | integer, 1900-2100 | no | Year of the past paper. Leave out for other tasks |
| `paper` | text, up to 100 | no | Which paper that year, such as `Paper 1` |
| `question_number` | string, up to 20 | no | Number in the paper, such as `7` or `12(b)`. Letters, digits and round brackets |
| `source` | text, up to 500 | for past papers | Where the task comes from, with any acknowledgement it needs. Required with `year`, `paper` or `question_number` |
| `author` | text, up to 100 | no | Who wrote the task, such as a teacher. A name that may be shown publicly, never an email address or other contact details |
| `modified` | string | yes | When the content last changed, in UTC: `2026-12-26T14:30:00Z` |
| `question` | list of 1-200 [blocks](#blocks) | yes | What the learner sees, in order |
| `answers` | list of [answers](#answers) | yes | One for each question part, in the same order |
| `explanation` | list of up to 50 [steps](#explanation) | no | The worked solution |

`modified` changes only when something else in the task changes, including its media.

Total marks, answer types and the list of media aren't stored. They are worked out from the blocks and
answers, so they can't disagree with them.

A task doesn't have to come from a past paper. One written by a teacher leaves out `year`, `paper` and
`question_number`, and can have an `author`.

## Blocks

Every block has a `type`.

### `text`

| Field | Type | Required | Meaning and allowed values |
|---|---|---|---|
| `text` | LaTeX text, up to 5000 | yes | A paragraph |
| `marks` | integer, 1-100 | no | Marks for the question asked here. Makes the block a **question part** |
| `part` | slug, up to 100 | see below | Name of the part, such as `a` or `b-ii` |

A task needs at least one question part. With several, each needs a different `part`; with one, it can
be left out. `part` isn't shown, so the text still starts with "(a)". Blocks without marks can't have
one.

### `formula`

| Field | Type | Required | Meaning and allowed values |
|---|---|---|---|
| `latex` | text, up to 2000 | yes | LaTeX without dollar signs, shown on its own line |

### `image`

For photos, maps and things too complex to draw as a diagram.

| Field | Type | Required | Meaning and allowed values |
|---|---|---|---|
| `path` | string, up to 200 | yes | Path in the zip. Lowercase letters, digits, hyphens and `/`, then `.png`, `.jpg` or `.webp` |
| `description` | text, up to 1000 | yes | Everything a learner who can't see it needs to answer |
| `width`, `height` | integer, 1-10000 | yes | Size to show it at, in pixels; it shrinks on small screens |

### `diagram`

| Field | Type | Required | Meaning and allowed values |
|---|---|---|---|
| `description` | text, up to 1000 | yes | Everything a learner who can't see it needs to answer |
| `width`, `height` | number, above 0, up to 10000 | yes | Size of the drawing area, in units of your choice |
| `shapes` | list of 1-200 shapes | yes | Drawn in order |

Positions are `[x, y]` from the bottom left, with y pointing up. Everything has to fit in the drawing
area; for a label, that means its `at`.

| Shape `type` | Fields |
|---|---|
| `point` | `at` |
| `line` | `start` and `end`, which differ; optional `dashed` and `arrow` (at the end), both `false` by default |
| `polygon` | `points`: 3-100 different corners, not all on one line |
| `circle` | `centre`, `radius` |
| `arc` | `centre`, `radius`, `start_angle`, `end_angle`: drawn counterclockwise, in degrees from the positive x-axis, from 0 to below 360, and different |
| `label` | `at`; `text` (LaTeX text, up to 60); optional `placement` relative to `at`: `centre` (default), `above`, `below`, `left` or `right` |

## Answers

Every answer has these fields, and more depending on its `type`:

| Field | Type | Required | Meaning and allowed values |
|---|---|---|---|
| `type` | string | yes | `number` or `text` |
| `part` | slug | if the question part has one | The part it answers |
| `marking_notes` | list of up to 50 LaTeX texts, up to 2000 each | no | How marks are given |

### `number`

`accepted` is required: a list of 1-50 values, any of which is right.

| Field | Type | Required | Meaning and allowed values |
|---|---|---|---|
| `value` | number | yes | The answer |
| `tolerance` | number, 0 or more | no | How far from `value` is still right. 0 by default |
| `unit` | text, up to 50 | no | Such as `m` or `cm²` |

### `text`

For words, code and, until they have their own type, formulas. `accepted` is a list of up to 50 LaTeX
texts, up to 2000 each. It can be left out for open questions, but then `marking_notes` is required.

More types will come from [#15](https://github.com/Zlody1/sqa-learn/issues/15).

## Explanation

Each step is an object with `blocks`, a list of 1-50 blocks of any type. They can't have `marks`.

## Changing the format

**Additions keep the version number.** A new block, shape or answer type, or a new optional field,
leaves existing tasks valid:

1. Add the model in `tasks.py`. A block that shows a file extends `MediaBlock`, and a new kind of file
   also goes in `MEDIA_TYPES` and `_check_media` in `task_file.py`.
2. Give every new block type that isn't text a `description`. A page that is older than the task shows
   it in place of the block.
3. For blocks and shapes, follow "To add a block type" in
   [architecture.md](architecture.md#how-a-task-reaches-the-screen).
4. Update this page and the JSON Schema.

**Anything that makes an existing task invalid or changes its meaning needs a new version**, such as
renaming a field or making one required:

1. Raise `FORMAT_VERSION` in `tasks.py`, and the number `format_version` allows.
2. In `task_file.py`, add a function to `UPGRADES` that turns the previous version's content into the
   new one. Keep the older ones: a file goes through them one at a time.
3. Test it with a task in the old version, and update this page and the JSON Schema.

The backend upgrades older tasks each time it reads them, so files don't have to be converted. To
convert one, unpack it and assemble it again; `modified` stays the same. Files with a newer version than
the backend knows are rejected, so deploy the backend first.

## Example

The zip holds this `task.json` and `pond.jpg`.

```json
{
  "format_version": 1,
  "id": "round-pond",
  "title": "A round pond",
  "subject": "Mathematics",
  "level": "National 5",
  "topics": ["Circles", "Area"],
  "year": 2026,
  "paper": "Paper 2",
  "question_number": "4",
  "source": "Invented for this page; not from a real paper",
  "modified": "2026-12-26T14:30:00Z",
  "question": [
    { "type": "text", "text": "A park has a circular pond with centre $O$." },
    {
      "type": "image",
      "path": "pond.jpg",
      "description": "A round pond seen from above.",
      "width": 640,
      "height": 480
    },
    {
      "type": "diagram",
      "description": "Circle with centre O and a radius of 3 metres.",
      "width": 8,
      "height": 8,
      "shapes": [
        { "type": "circle", "centre": [4, 4], "radius": 3 },
        { "type": "line", "start": [4, 4], "end": [7, 4], "dashed": true },
        { "type": "point", "at": [4, 4] },
        { "type": "label", "at": [4, 4], "text": "$O$", "placement": "left" },
        { "type": "label", "at": [5.5, 4], "text": "3 m", "placement": "above" }
      ]
    },
    {
      "type": "text",
      "text": "(a) Calculate the area of the pond. Give your answer to 1 decimal place.",
      "marks": 2,
      "part": "a"
    },
    {
      "type": "text",
      "text": "(b) The radius is doubled. Explain what happens to the area.",
      "marks": 1,
      "part": "b"
    }
  ],
  "answers": [
    {
      "part": "a",
      "type": "number",
      "accepted": [{ "value": 28.3, "tolerance": 0, "unit": "m²" }],
      "marking_notes": ["1 mark: $\\pi \\times 3^2$", "1 mark: 28.3 square metres"]
    },
    {
      "part": "b",
      "type": "text",
      "accepted": ["It becomes 4 times as large"],
      "marking_notes": ["1 mark: 4 times, with a reason such as $(2r)^2 = 4r^2$"]
    }
  ],
  "explanation": [
    {
      "blocks": [
        { "type": "text", "text": "Use the formula for the area of a circle:" },
        { "type": "formula", "latex": "A = \\pi r^2 = \\pi \\times 3^2 = 28.27\\ldots \\approx 28.3" }
      ]
    },
    {
      "blocks": [
        { "type": "text", "text": "Doubling $r$ gives $\\pi (2r)^2 = 4 \\pi r^2$, which is 4 times the area." }
      ]
    }
  ]
}
```
