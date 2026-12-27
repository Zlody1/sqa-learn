#!/usr/bin/env bash
# Runs on the VM, next to the Compose files. Reads a registry token from stdin.
set -euo pipefail

: "${COMPOSE_PROJECT_NAME:?}" "${IMAGE_PREFIX:?}" "${IMAGE_TAG:?}" "${WEB_PORT:?}" "${REGISTRY_USER:?}"
export COMPOSE_PROJECT_NAME IMAGE_PREFIX IMAGE_TAG WEB_PORT
export COMPOSE_FILE=compose.yaml:compose.stage.yaml

# Outside the deployment files, so deploying never touches the tasks.
export TASKS_DIR="${TASKS_DIR:-/srv/$COMPOSE_PROJECT_NAME/tasks}"
mkdir -p "$TASKS_DIR"

cd "$(dirname "$0")"

# Keep the short-lived token out of the VM's shared Docker config.
DOCKER_CONFIG="$(mktemp -d)"
export DOCKER_CONFIG
trap 'rm -rf "$DOCKER_CONFIG"' EXIT

docker login ghcr.io --username "$REGISTRY_USER" --password-stdin
docker compose pull
docker compose up --detach --no-build --wait --wait-timeout 90

curl --fail --silent --show-error --max-time 10 \
  --header 'Content-Type: application/json' \
  --data '{"message":"deployed"}' \
  "http://127.0.0.1:${WEB_PORT}/api/echo"
echo

# The VM is shared: remove only this project's images, never prune everything.
# Without --force, Docker keeps any image a container still uses.
docker image ls --filter "reference=$IMAGE_PREFIX/*" --format '{{.Repository}}:{{.Tag}}' |
  while read -r image; do
    if [[ $image != *":$IMAGE_TAG" ]]; then
      docker image rm "$image" || echo "Kept $image"
    fi
  done
