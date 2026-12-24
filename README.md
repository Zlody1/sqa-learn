# SQA Learn

Practice for SQA exams: pick a subject, get tasks, have solutions checked and track results.
This is the starting template: a welcome page and an echo endpoint.

Unofficial project, not affiliated with or endorsed by Qualifications Scotland (formerly SQA).

| Path | What |
|---|---|
| `frontend/` | React, TypeScript, Vite |
| `backend/` | Python, FastAPI |
| `deploy/` | Staging deploy script and host Nginx site |
| `.github/workflows/` | CI and staging deployment |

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

## Environments

| Environment | Branch | Address |
|---|---|---|
| local | any | localhost |
| stage | `develop` | sqa-stage.figmat.com |
| prod | `master` | sqa.figmat.com (deployment not set up yet) |

Request path on the VM: host Nginx → frontend container (`127.0.0.1:8081`) → `/api` to the backend container.

## Staging logs

Container logs go to the VM's system journal, so they outlast deployments. Connect to the VM first:

```sh
gcloud compute ssh <vm> --project=<project> --zone=<zone> --tunnel-through-iap
```

Watch live (Ctrl+C stops watching, not the app):

```sh
# Both containers together
sudo journalctl -f CONTAINER_NAME=sqa-stage-backend-1 CONTAINER_NAME=sqa-stage-frontend-1
# Backend only, starting with the last 100 lines
sudo journalctl -f -n 100 CONTAINER_NAME=sqa-stage-backend-1
```

Look back:

```sh
sudo journalctl --since "1 hour ago" CONTAINER_NAME=sqa-stage-backend-1
sudo journalctl --since "2026-01-31 14:00" --until "2026-01-31 15:00" CONTAINER_NAME=sqa-stage-backend-1
# Search the text, ignoring case
sudo journalctl --since today CONTAINER_NAME=sqa-stage-backend-1 | grep -i error
```

Other places to look:

| What | Where |
|---|---|
| Container status and health | `sudo docker ps -a --filter name=sqa-stage` |
| Host Nginx (HTTPS problems, 502s) | `sudo tail -f /var/log/nginx/access.log /var/log/nginx/error.log` |
| Docker itself | `sudo journalctl -u docker -b` |
| Out-of-memory kills | `sudo journalctl -k -b \| grep -i oom` |
| Deployments | "Deploy stage" in the repository's Actions tab |

Journald deletes the oldest entries when it reaches its size limit; `journalctl --disk-usage` shows
the current size. For logs to survive reboots, `/var/log/journal` must exist on the VM. If it doesn't:

```sh
sudo mkdir -p /var/log/journal
sudo systemctl restart systemd-journald
sudo journalctl --flush
```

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
