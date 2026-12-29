# SQA Learn

Practice for SQA exams: pick a subject, get tasks, have solutions checked and track results.
So far it shows sample tasks by subject, level and topic, with their answers and marking instructions on request;
answers can't be entered yet.

Unofficial project, not affiliated with or endorsed by Qualifications Scotland (formerly SQA).

| Path | What |
|---|---|
| `frontend/` | React, TypeScript, Vite |
| `backend/` | Python, FastAPI |
| `sample_tasks/` | Original sample tasks, for development and tests |
| `deploy/` | Staging deploy script and host Nginx site |
| `.github/workflows/` | CI and staging deployment |
| `docs/` | [Architecture](docs/architecture.md), [the reasons behind decisions](docs/decisions.md), the [task file format](docs/task-format.md) and [adding a past paper](docs/past-papers.md) |

## Run locally

Needs [uv](https://docs.astral.sh/uv/) and Node 26. In two terminals:

```sh
cd backend && uv sync && uv run uvicorn app.main:app --reload
```

```sh
cd frontend && npm ci && npm run dev
```

Open <http://localhost:5173>. API docs are at <http://localhost:8000/api/docs>.

To run the containers as deployed: `docker compose up --build`, then open <http://localhost:8080>.

## Checks

```sh
cd backend && uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest
```

```sh
cd frontend && npm run lint && npm test && npm run build
```

Browser end-to-end tests (needs Chromium installed once via `npx playwright install chromium`):

```sh
cd frontend && npm run test:e2e
```

## Environments

| Environment | Branch | Address |
|---|---|---|
| local | any | localhost |
| stage | `develop` | sqa-stage.figmat.com |
| prod | `master` | sqa.figmat.com (deployment not set up yet) |

Request path on the VM: host Nginx → frontend container (`127.0.0.1:8081`) → `/api` to the backend container.

## Tasks on the server

Stage reads task files from `/srv/sqa-stage/tasks` on the VM. Changes show on the next page load, without
a restart or deployment. The folder starts empty. Once, make your own account its owner:

```sh
gcloud compute ssh <vm> --project=<project> --zone=<zone> --tunnel-through-iap \
  --command='sudo mkdir -p /srv/sqa-stage/tasks && sudo chown "$USER" /srv/sqa-stage/tasks'
```

Then copy task files there, for example the samples:

```sh
gcloud compute scp sample_tasks/*.zip <vm>:/srv/sqa-stage/tasks/ \
  --project=<project> --zone=<zone> --tunnel-through-iap
```

- **Check a file first:** `cd backend && uv run python -m app.task_tool check <file>.zip`. An invalid file
  is skipped, and `backend.log` says why.
- **To correct a task,** copy the new zip over the old one, with the same name. Two files with the same
  task `id` don't replace each other: only the first is shown.
- **To remove a task,** delete its file.
- Replace files, not the folder itself, and keep the originals: nothing backs the folder up.

How to make a task file is in the [specification](docs/task-format.md#making-and-checking-files), and how
to check and add a whole past paper is in [past-papers.md](docs/past-papers.md).

## Staging logs

Container logs are files on the VM, one per container and day, kept for 30 days. They outlast
deployments, and reading them needs no sudo. Connect to the VM first:

```sh
gcloud compute ssh <vm> --project=<project> --zone=<zone> --tunnel-through-iap
cd /var/log/sqa-stage
```

| File | Covers |
|---|---|
| `backend.log`, `frontend.log` | today |
| `backend.log-20260131` | yesterday (named after the day it covers) |
| `backend.log-20260130.gz` | older days, compressed |

Files rotate soon after midnight, so the first few lines of a day can be in the previous file.

```sh
# Watch both live (Ctrl+C stops watching, not the app)
tail -f backend.log frontend.log
# Search every day we have; zgrep reads plain and compressed files
zgrep -hi error backend.log*
# Search one month
zgrep -h '" 500' backend.log-202601*
# Count requests per day
zgrep -c 'HTTP/1.1"' backend.log*
```

How it works: containers log to the system journal, and rsyslog copies their lines to the files.
Rotation is set in `deploy/logs/logrotate.conf`, where `rotate 30` is the number of days to keep.
After changing anything in `deploy/logs`, repeat the logs step of the staging setup.

Other places to look:

| What | Where |
|---|---|
| Container status and health | `sudo docker ps -a --filter name=sqa-stage` |
| Host Nginx (HTTPS problems, 502s) | `sudo tail -f /var/log/nginx/access.log /var/log/nginx/error.log` |
| Docker itself | `sudo journalctl -u docker -b` |
| Out-of-memory kills | `sudo journalctl -k -b \| grep -i oom` |
| Lines missing from the files | `sudo journalctl CONTAINER_NAME=sqa-stage-backend-1` |
| Deployments | "Deploy stage" in the repository's Actions tab |

## Staging setup (once)

1. **DNS:** point `sqa-stage.figmat.com` at the VM.
2. **VM:** install Docker with the Compose plugin, and check that port 8081 is free.
3. **Nginx:** copy `deploy/nginx/sqa-stage.figmat.com.conf` into `sites-available`, link it from
   `sites-enabled` (otherwise Certbot edits the `default` site instead), run
   `sudo nginx -t`, reload Nginx, then run `sudo certbot --nginx -d sqa-stage.figmat.com`.
4. **Google Cloud:** create a service account and a Workload Identity Federation provider restricted
   to this repository and the `develop` branch. Turn on OS Login for the VM. The account needs
   `roles/iap.tunnelResourceAccessor` and `roles/compute.viewer` on the project,
   `roles/compute.osAdminLogin` on the VM, and `roles/iam.serviceAccountUser` on the VM's service
   account. Allow TCP 22 from the IAP range `35.235.240.0/20`.
5. **GitHub repository variables** (Settings → Secrets and variables → Actions → Variables):
   `GCP_PROJECT`, `GCP_ZONE`, `GCP_VM`, `GCP_SERVICE_ACCOUNT`, `GCP_WORKLOAD_IDENTITY_PROVIDER`.
6. Set `STAGE_DEPLOY_ENABLED` to `true`. Until then the deploy job is skipped.
7. **Logs:** copy the configs to the VM, then run the setup there from your own account. That account
   is the one that can read the logs without sudo. The script installs rsyslog and logrotate if needed.

   ```sh
   gcloud compute scp --recurse deploy/logs <vm>: --project=<project> --zone=<zone> --tunnel-through-iap
   gcloud compute ssh <vm> --project=<project> --zone=<zone> --tunnel-through-iap --command='sudo bash logs/setup.sh'
   ```
