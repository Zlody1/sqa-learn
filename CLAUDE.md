# SQA Learn

Hobby and study project that helps learners prepare for SQA exams (Scottish qualifications) from
past papers. Users will pick a subject, get tasks, have solutions checked and track their results.
Few users expected; running costs should stay close to zero.

Setup, run and check commands are in `README.md`. This repo will be **public**: never commit
secrets, personal data or past paper files.

## Status (2026-12-25) - update this section as things change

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
- Whiteboard for tasks (issue #2): `/tasks/<id>` shows typed blocks from `GET /api/tasks/{id}`, and
  `/` groups all tasks by subject with direct links. Format and validation are in
  `backend/app/tasks.py` (supports `arc` shapes and `arrow` lines), 11 original samples in
  `backend/app/sample_tasks`, display in `frontend/src/board`, Playwright E2E tests in
  `frontend/e2e/` and CI. The chalkboard and the switch between them are in #30 (replace the
  colour variables in `board.css`).
- `frontend/design/` holds static design drafts with past paper wording: it's in `.gitignore`, don't commit it.

Never run yet:
- Deleting old images from the registry (starts above 30 versions per image).
- Containers on the local machine: Docker isn't available in WSL.

Not checked on the VM yet:
- The one-time log setup, `deploy/logs/setup.sh` (last step of the staging setup in the README).
- That Docker and Nginx start at boot (`systemctl is-enabled docker nginx`).

Next steps:
1. Turn on Docker Desktop's WSL integration (uv, and Node 26 through nvm, are installed).
2. Create `master` when prod is needed; `develop` is the only branch so far.
3. Database and login.

## Decisions by the user

- Stage logs are plain files, readable without sudo, with our own retention.
- Python backend with type hints (Go was considered), React frontend.
- Environments: local, stage (deployed from `develop`), prod (deployed from `master`).
  Only stage for now, on an existing shared GCP VM that already runs Nginx.
- Domain: `sqa.figmat.com`.
- No database in the template yet.
- Users will have accounts, using OAuth with several common providers.
- Terraform will be added later.
- Tools that parse past papers into tasks are built separately and aren't part of this repo yet.
- Ticket-first workflow, except for documentation-only changes; always a branch and a PR into `develop`.

## Assumptions to confirm

- None at the moment.

## Proposed, not confirmed by the user

- **Supabase** for Postgres and login, replacing the earlier SQLite idea. FastAPI would own all data
  access and verify Supabase's login tokens; the frontend would use Supabase only for login. Local
  development would use Postgres in Docker. Free plan when checked: 2 projects, 500 MB database,
  pauses after a week without activity, no backups (so schedule our own export).
- **Task format** shared with the parser tools: extend the models in `backend/app/tasks.py` with year,
  question number, accepted answers and marking notes.
- **SymPy** for checking whether maths answers are equivalent.

## Constraints

- SQA became Qualifications Scotland in February 2026. Past papers may be reproduced to support its
  qualifications only non-commercially, and third-party material inside them may need separate
  permission. Check https://www.sqa.org.uk/sqa/116107.html before publishing tasks.
- Many users will be under 18: collect as little personal data as possible and check UK rules on
  children's data before launch.

## Conventions

- Workflow: start work from a GitHub ticket (issue), except for changes that only touch documentation
  (`README.md`, `CLAUDE.md` and other Markdown files). Every change, documentation included, gets its
  own branch and a PR into `develop`. Never push directly to `develop`.
- Backend: mypy strict, ruff, and typed request and response models on every endpoint.
- The frontend calls the API at the relative path `/api`, so there is no CORS setup.
- Run the README checks for whichever side changed before calling work done.
