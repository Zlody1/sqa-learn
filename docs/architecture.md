# Architecture

What the system looks like today and how the parts fit together. The reasons behind it are in
[decisions.md](decisions.md); what comes next is in the
[roadmap](https://github.com/Zlody1/sqa-learn/issues/20).

## Overview

```mermaid
flowchart LR
    learner([Learner's browser])
    subgraph vm[Google Cloud VM, shared with other sites]
        nginx[Host Nginx<br/>HTTPS]
        subgraph compose[Docker Compose project: sqa-stage]
            frontend[frontend container<br/>Nginx and built React app]
            backend[backend container<br/>FastAPI]
        end
        tasks[(Folder of task zips<br/>/srv/sqa-stage/tasks)]
    end
    learner -->|HTTPS| nginx
    nginx -->|127.0.0.1:8081| frontend
    frontend -->|/api, port 8000| backend
    backend -->|mounted, read only| tasks
```

There is no database, login or LLM yet. The backend keeps nothing between requests, so the
containers can be replaced at any time without losing data.

| Part | Technology | Job |
|---|---|---|
| `frontend/` | React, TypeScript, Vite, KaTeX | Shows the task list and draws tasks on the board |
| `backend/` | Python, FastAPI, Pydantic | Validates tasks and serves them through the API |
| `compose.yaml` | Docker Compose | Runs both containers, locally and on stage |
| `compose.stage.yaml` | Docker Compose | Adds the stage logging settings |
| `deploy/` | Shell, Nginx, rsyslog, logrotate | Deployment script and files installed on the VM |
| `.github/workflows/` | GitHub Actions | Checks and stage deployment |

## How a task reaches the screen

```mermaid
sequenceDiagram
    participant F as Task files (zip)
    participant B as Backend
    participant R as React app
    Note over F,B: At startup, and when a file changes
    F->>B: Read every file
    B->>B: Validate (an invalid file is skipped and logged)
    Note over B,R: When a learner opens /tasks/island-map
    R->>B: GET /api/tasks/island-map
    B-->>R: Question as an ordered list of blocks
    R->>R: Draw each block in order
    R->>B: GET /api/tasks/island-map/media/island-map.png
    F->>B: Read that file from the zip
    B-->>R: Image
```

A task is a zip file with a `task.json` and its media, specified in [task-format.md](task-format.md).
`backend/app/tasks.py` defines the content and `backend/app/task_file.py` reads and writes the zip. The
API sends only the question. The page asks for the answers when the learner presses "Show answers"; the
explanation stays in the backend for now.

Task files are in a folder outside the containers, which Compose mounts at `/tasks`. For each request,
the backend (`task_store.py`) checks which files changed and reads only those, so adding, replacing or
removing a file needs no restart. A whole past paper is checked against its marking instructions and added to
a folder with a command (`paper.py`, [past-papers.md](past-papers.md)). The 12 samples in `sample_tasks/` are what development and the tests
use; they aren't in the image.

A question is a list of typed blocks. `frontend/src/tasks.ts` repeats the backend's types by hand, so
**change both together**.

| Block | Stored as | Drawn as | If it is broken |
|---|---|---|---|
| Text | Plain text with LaTeX between `$` signs, optional marks | HTML and KaTeX | Shows the LaTeX source |
| Formula | LaTeX | KaTeX; scrolls inside its own block | Shows the LaTeX source |
| Diagram | Shapes with coordinates, and a description | SVG, with labels as HTML on top | Rejected by the backend |
| Image | Path, description and size | `<img>` from the API | Shows the description |
| Choice | Options made of the blocks above | List lettered A, B, C; can't be selected yet | Each option as above |

A block or shape type that the page doesn't know, because the page is older than the task, is replaced
by a message and the block's description.

Diagram coordinates start at the bottom left with y pointing up, as in maths. SVG points down, so
`Diagram.tsx` flips them.

To add a block type: add the model in `tasks.py`, the type in `tasks.ts`, a case in
`BlockView` in `Board.tsx`, a sample task that uses it, and tests on both sides. For a shape, the case
goes in `Drawing` in `Diagram.tsx`, with its name in `KNOWN_SHAPES`. An answer type needs a case in
`RightAnswer` in `Answers.tsx`. Then update the specification.

## Pages

| Address | Shows |
|---|---|
| `/` | Every subject |
| `/subjects/{subject}` | The subject's past papers, with a choice of level, a topic search and a list of all topics |
| `/tasks/{id}` | A task on the board |
| `/api-check` | A form that calls `/api/echo`, for checking by hand; nothing links to it |

A subject page takes `?level=higher` and so on, and keeps the topic search in `?topic=`. Without a level it
shows National 5, or a level that has past papers. The menu leaves out tasks that aren't from a past paper,
such as the samples; their own addresses still work. Subjects and levels in addresses are lowercase with hyphens
(`slug` in `papers.ts`). Every link loads a new page; there is no router library.

The site has one dark design, whatever the device's setting. Its colours are variables at the top of
`menu.css` and `board/board.css`; pictures get a light frame, because they are made for a light page.

## API

| Endpoint | Returns |
|---|---|
| `GET /api/tasks` | Title, subject, level, topics and past paper of every task, without blocks |
| `GET /api/tasks/{id}` | One task's question, without answers or explanation, or 404. A past paper question comes with its `source`, which the page shows |
| `GET /api/tasks/{id}/answers` | The task's answers with all their marking instructions, or 404 |
| `GET /api/tasks/{id}/media/{path}` | A media file from the task's zip, or 404. Browsers ask each time whether their copy is still right |
| `GET /api/health` | `{"status": "ok"}`, used by the container health check |
| `POST /api/echo` | The same message; used to check that the frontend reaches the backend |

Interactive documentation is at `/api/docs`.

## Environments

| | Local development | Stage | Production |
|---|---|---|---|
| Address | `localhost:5173` | `sqa-stage.figmat.com` | `sqa.figmat.com`, not set up yet |
| Runs as | Vite and Uvicorn, restarted on changes | Two containers | |
| `/api` is passed on by | Vite | The frontend container's Nginx | |
| Deployed from | | `develop`, on every push | `master` |

The app always calls `/api` on its own address, so its code is the same everywhere.

## Checks and deployment

```mermaid
flowchart LR
    push[Push to develop] --> ci
    subgraph ci[Checks, side by side]
        be[Backend]
        fe[Frontend]
        e2e[Browser tests]
        containers[Containers]
    end
    ci --> build[Build images and<br/>push to ghcr.io]
    build --> login[Short-lived login<br/>to Google Cloud]
    login --> copy[Copy Compose files<br/>and deploy.sh to the VM]
    copy --> run[deploy.sh: pull, start,<br/>wait until healthy, test echo]
    run --> clean[Delete old images]
```

- The same checks run on pull requests, without deploying.
- Images are tagged with the commit, so what runs on stage can always be traced to the code.
- Containers are replaced in place, so there can be a short interruption.
- There is no automatic rollback. To go back, revert the commit on `develop`.

## Logs on stage

```mermaid
flowchart LR
    containers[Containers] --> journal[System journal]
    journal --> rsyslog --> files["/var/log/sqa-stage/*.log"]
    files --> logrotate[logrotate: a file per day,<br/>kept for 30 days]
```

The files need a one-time setup on the VM. How to read them is in the
[README](../README.md#staging-logs).

## Limits to keep in mind

- **Memory:** the VM has 1 GB for all its sites. The backend may use 256 MB and the frontend 64 MB.
- **Public repo:** no secrets, personal data or past paper content, including in issues.
- **Young users:** most learners are under 18, so collect as little as possible
  ([#22](https://github.com/Zlody1/sqa-learn/issues/22)).
- **Cost:** stay close to zero. LLM calls made for each attempt would grow with use; anything
  generated once per task doesn't.
