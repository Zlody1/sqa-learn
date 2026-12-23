# SQA Learn

Hobby and study project that helps learners prepare for SQA exams (Scottish qualifications) from
past papers. Users will pick a subject, get tasks, have solutions checked and track their results.
Few users expected; running costs should stay close to zero.

Setup, run and check commands are in `README.md`. This repo will be **public**: never commit
secrets, personal data or past paper files.

## Status (2026-12-23) - update this section as things change

Done:
- Template: React welcome page with a form that calls the FastAPI `POST /api/echo` endpoint.
- Lint, type checks, tests and frontend build passed; echo worked through the Vite proxy.
- CI and stage deployment workflows, Compose file, Dockerfiles, Nginx configs, deploy script.
- Public repo `Zlody1/sqa-learn`. CI passes on `develop`, including image builds and an echo through
  the frontend container's Nginx.

Never run yet:
- The host Nginx config, `deploy/deploy.sh`, and the stage workflow's `deploy` and `cleanup` jobs
  (they need the staging setup). Docker isn't available in WSL.

Next steps:
1. Turn on Docker Desktop's WSL integration (uv, and Node 26 through nvm, are installed).
2. Create `master` when prod is needed; `develop` is the only branch so far.
3. Install Docker on the VM (1 GB RAM, 1 GB swap, shared), then the staging setup from the README. The deploy job is skipped until `STAGE_DEPLOY_ENABLED` is `true`.
4. Database and login.

## Decisions by the user

- Python backend with type hints (Go was considered), React frontend.
- Environments: local, stage (deployed from `develop`), prod (deployed from `master`).
  Only stage for now, on an existing shared GCP VM that already runs Nginx.
- Domain: `sqa.figmat.com`.
- No database in the template yet.
- Users will have accounts, using OAuth with several common providers.
- Terraform will be added later.
- Tools that parse past papers into tasks are built separately and aren't part of this repo yet.

## Assumptions to confirm

- Stage address `sqa-stage.figmat.com` and port 8081 on the VM.
- Images go to GitHub's container registry (free for public repos).

## Proposed, not confirmed by the user

- **Supabase** for Postgres and login, replacing the earlier SQLite idea. FastAPI would own all data
  access and verify Supabase's login tokens; the frontend would use Supabase only for login. Local
  development would use Postgres in Docker. Free plan when checked: 2 projects, 500 MB database,
  pauses after a week without activity, no backups (so schedule our own export).
- **Task format** shared with the parser tools: typed Python models with subject, level, year,
  question, marks, accepted answers and marking notes.
- **SymPy** for checking whether maths answers are equivalent.

## Constraints

- SQA became Qualifications Scotland in February 2026. Past papers may be reproduced to support its
  qualifications only non-commercially, and third-party material inside them may need separate
  permission. Check https://www.sqa.org.uk/sqa/116107.html before publishing tasks.
- Many users will be under 18: collect as little personal data as possible and check UK rules on
  children's data before launch.

## Conventions

- Backend: mypy strict, ruff, and typed request and response models on every endpoint.
- The frontend calls the API at the relative path `/api`, so there is no CORS setup.
- Run the README checks for whichever side changed before calling work done.
