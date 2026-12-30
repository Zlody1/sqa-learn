# SQA Learn

Hobby and study project that helps learners prepare for SQA exams (Scottish qualifications) from
past papers. Users will pick a subject, get tasks, have solutions checked and track their results.
Few users expected; running costs should stay close to zero.

Setup, run and check commands are in `README.md`. This repo will be **public**: never commit
secrets, personal data or past paper files.

## Workflow

- Work starts from a GitHub issue. `P1`-`P4` labels say how soon, "blocked by" links show the
  dependencies, and the roadmap (issue #20) shows the stages and what each is for.
- **No ticket needed** for changes that only touch documentation: `README.md`, `CLAUDE.md` and other
  Markdown files. Anything that changes code, configuration, CI or deployment needs one.
- Make a new branch for each ticket or documentation change, and open a pull request into `develop`.
  `develop` is protected: it needs a pull request with passing CI, and every merge deploys stage.
- `docs/architecture.md` describes the system; update it when the structure changes. Record decisions
  that would be hard to recall later in `docs/decisions.md`, with the reason and what was turned down.
  Ask for the reason if the user didn't give one.
- Mention the issue in the pull request, with `Closes #<number>` when it finishes the ticket.

### Priorities

- At most 3 open tickets in P1 and 5 in P2. The epic and roadmap issues don't count.
- **When a ticket closes, pull one up:** fill its place from the level below, and so on down to P4.
  Claude suggests which, and the user decides. Ask in this order: does it unblock others, help
  learners now, teach something or suit a portfolio, or have a real deadline?
- New tickets start in P4. To enter P1 or P2 directly, another ticket has to move down. Urgent
  problems (a broken site, security) skip this.
- Every fifth ticket is one the user picks because they want to, from any level.
- At the end of each roadmap stage, go through P4: move up, keep or close. Close a ticket that was
  already kept twice.

## Status (2026-12-26) - update this section as things change

Done:
- Template: React welcome page with a form that calls the FastAPI `POST /api/echo` endpoint.
- Lint, type checks, tests and frontend build passed; echo worked through the Vite proxy.
- CI and stage deployment workflows, Compose file, Dockerfiles, Nginx configs, deploy script.
- Public repo `Zlody1/sqa-learn`. CI passes on `develop`, including image builds and an echo through
  the frontend container's Nginx.

- Stage is live at https://sqa-stage.figmat.com and deploys on every push to `develop`. GitHub logs in
  through Workload Identity Federation, IAP and OS Login (short-lived certificates, no stored keys).
- The VM has 1 GB RAM and 1 GB swap and is shared with other sites, so containers have memory limits.
  Its Nginx site file has the HTTPS part written in, so it differs from the one in `deploy/nginx`.
- Each deploy removes the previous images from the VM; confirmed in the deployment logs.
- Successful health checks (`/api/health`) are left out of the backend log (`backend/app/access_log.py`).
- Stage logs as files in `/var/log/sqa-stage`: containers → journal (`compose.stage.yaml`) → rsyslog →
  daily files kept 30 days (`deploy/logs`). Tested locally with a private rsyslog and logrotate.
- Task board (issue #2): `/tasks/<id>` shows typed blocks from `GET /api/tasks/{id}`, display is in
  `frontend/src/board`, Playwright E2E tests in `frontend/e2e/` and CI. The chalkboard and
  the switch between them are in #30 (replace the colour variables in `board.css`).
- Task files (issue #8): a zip with `task.json` and its media, specified in `docs/task-format.md`. Models
  are in `backend/app/tasks.py`, zip reading and writing in `task_file.py`, and the command line tool
  (`assemble`, `check`, `schema`) in `task_tool.py`. 12 original samples are in
  `sample_tasks/`; to change one, unpack it, edit it and assemble it again. The API
  doesn't send explanations yet (#6).
- Menu (issue #46): `/` lists the subjects, and `/subjects/<subject>` has a level choice, a topic search and
  the past papers (`frontend/src/MenuPage.tsx`). The echo form moved to `/api-check`.
  Tasks that aren't from a past paper, such as the samples, aren't listed but open at `/tasks/<id>`.
  The whole site has one dark design, chosen by the user from several; colours are variables at the top of
  `menu.css` and `board.css`.
- "Show answers" on the task page (issue #43) shows an answer's marking instructions
  (`frontend/src/board/Answers.tsx`), from `GET /api/tasks/{id}/answers`. Entering answers is #5.
- Answer types (issue #34): `number`, `text`, `points` and `choice`, each with all its marking instructions.
  The specification lists the planned types; until they exist, use `text`.
- Tasks are read from the folder in `TASKS_DIR` (`backend/app/task_store.py`), without a restart when files
  change. Local default: `sample_tasks/`. Stage: `/srv/sqa-stage/tasks`, mounted into the backend; it
  starts empty (README, "Tasks on the server").
- Past papers (issue #49): `check-paper` and `add-paper` in `task_tool.py` compare a paper's tasks with the parts
  and marks of both documents, and add all of them or none (`backend/app/paper.py`, `docs/past-papers.md`).
  No real paper has been added yet: National 5 Biology 2026 still needs its Section 1 questions.
- Skill `add-past-paper` (issue #55): downloads a paper from the SQA site, makes its tasks and checks how they
  display. First used for National 5 Mathematics 2026, which is local only and waits for the user's review.
- `frontend/design/` holds static design drafts with past paper wording: it's in `.gitignore`, don't
  commit it.

Never run yet:
- Deleting old images from the registry (starts above 30 versions per image).
- Containers on the local machine: Docker isn't available in WSL.

Not checked on the VM yet:
- The one-time log setup, `deploy/logs/setup.sh` (last step of the staging setup in the README).
- That Docker and Nginx start at boot (`systemctl is-enabled docker nginx`).

Next steps are in the roadmap (issue #20). Not in a ticket: turn on Docker Desktop's WSL integration
(uv, and Node 26 through nvm, are installed).

## Decisions by the user

- Priorities: working features, experience and a portfolio come first; income and grants are a bonus.
- Stage logs are plain files, readable without sudo, with our own retention.
- Python backend with type hints (Go was considered), React frontend.
- Environments: local, stage (deployed from `develop`), prod (deployed from `master`).
  Only stage for now, on an existing shared GCP VM that already runs Nginx.
- Domain: `sqa.figmat.com`.
- No database in the template yet.
- Users will have accounts, using OAuth 2 with several common providers and no passwords.
- Terraform will be added later.
- A task is one internal zip file, `task.json` plus its media, read only by the backend (issue #8).
  The 12 samples stay in this repo; other task files won't be kept here.
- Tasks are in a folder on the server that is mounted into the container, not in the image.
- Tasks can come from past papers or be written by others, such as teachers, so paper details are
  optional and a task can have an author.
- Accepted answers aren't secret: we don't certify anyone.
- An answer holds all the marking instructions for its question part.
- Past papers are turned into tasks with the `add-past-paper` skill (`docs/decisions.md`, 22). The papers
  themselves stay outside this repo.

## Assumptions to confirm

- None at the moment.

## Proposed, not confirmed by the user

- **Database:** Supabase or SQLite, decided when issue #9 starts; both stay open until then.
- **Supabase** option, for Postgres and login. FastAPI would own all data
  access and verify Supabase's login tokens; the frontend would use Supabase only for login. Local
  development would use Postgres in Docker. Free plan when checked: 2 projects, 500 MB database,
  pauses after a week without activity, no backups (so schedule our own export).
- **SymPy** for checking whether maths answers are equivalent.

## Constraints

- SQA became Qualifications Scotland in February 2026. Past papers may be reproduced to support its
  qualifications only non-commercially, and third-party material inside them may need separate
  permission. Being non-commercial isn't enough by itself: ask for permission (issue #21) before
  publishing any past paper content. Rules: https://www.sqa.org.uk/sqa/116107.html
- Many users will be under 18: collect as little personal data as possible and check UK rules on
  children's data before launch.

## Conventions

- Backend: mypy strict, ruff, and typed request and response models on every endpoint.
- The frontend calls the API at the relative path `/api`, so there is no CORS setup.
- Run the README checks for whichever side changed before calling work done.
