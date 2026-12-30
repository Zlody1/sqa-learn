# Adding a past paper

How to add a whole past paper and make sure every answer belongs to its question. Each question is a
task file, described in [task-format.md](task-format.md).

**Never commit a paper, its answers or the tasks made from them**, and don't attach them to issues: this
repo is public. Don't put them on stage either until
[#21](https://github.com/Zlody1/sqa-learn/issues/21) is settled. The one exception is in
[decisions.md](decisions.md#10-only-original-tasks-until-we-have-permission).

## 1. Make the paper's folder

Outside this repo, make a folder with a task file for each question and a `paper.json`:

```text
n5-biology-2026/
  paper.json
  n5-biology-2026-s1-q1.zip
  ...
```

`paper.json` lists the parts and marks of both documents. **Copy each list from its own document**; copying
one from the other, or from the tasks, would hide the differences this is meant to find.

```json
{
  "question_paper": {
    "subject": "Biology",
    "level": "National 5",
    "year": 2026,
    "total_marks": 5,
    "sections": [
      { "paper": "Section 1", "parts": [["1", 1]] },
      { "paper": "Section 2", "parts": [["1(a)", 2], ["1(b)(i)", 1], ["1(b)(ii)", 1]] }
    ]
  },
  "marking_instructions": { "...": "the same fields" }
}
```

| Field | Meaning |
|---|---|
| `total_marks` | The total printed for the whole paper. This is how a missing section or booklet is noticed |
| `sections` | One for each group of questions that starts numbering from 1 |
| `paper` | The `paper` of the section's tasks, such as `Paper 1` or `Section 2`, which the menu shows. Leave it out if the tasks have none |
| `parts` | Every question part with its marks, numbered as in the paper |

A task's parts are matched by number: part `b-ii` of the task with `question_number` `3` is 3(b)(ii).

## 2. Check it

In `backend/`:

```sh
uv run python -m app.task_tool check-paper <paper folder>
```

It lists every problem: documents for different papers, parts missing or repeated in either document or
in the tasks, marks that differ, and totals that don't add up.

## 3. Compare every question with its answer

Matching numbers and marks don't prove that the content matches, so a person has to compare them. Start
the backend with the paper's folder, and the frontend as usual:

```sh
TASKS_DIR=<paper folder> uv run uvicorn app.main:app
```

Open each question from the menu, press "Show answers" and compare both with the original documents.

**Count the pictures too**, on every page of the question. `check-paper` can't notice a missing one, and it is
easy to overlook a picture on a question's second page. Each picture belongs directly above the question part
that needs it, or above the first one if several do, even where the paper prints it below, such as an empty
grid. A picture left out on purpose, for example because it belongs to someone else, needs to be mentioned to
whoever reviews the paper.

## 4. Add it

`check-paper` ends with a code for exactly this version of the paper. Giving it says that you compared the
questions and answers. After any change the code is different, and the paper needs another look.

```sh
uv run python -m app.task_tool add-paper <paper folder> <tasks folder> --reviewed <code>
```

Either all the tasks are added or none. Adding a corrected paper replaces its files. It stops if:

- the subject is already there with another spelling, such as `biology`, which would show it twice;
- a task there has the same `id` but is for another question, or the same question with another `id`;
- a task file that is already there can't be read.

The subject appears in the menu on the next page load. No restart is needed.

The tasks folder is on your own computer. Keep it as the original, and copy it to the server as the
[README](../README.md#tasks-on-the-server) describes.
