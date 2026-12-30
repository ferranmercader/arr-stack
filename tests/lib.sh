# Shared by the tests: a throwaway project with its own .env, folders and ports.
# shellcheck shell=bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

WORK="$(mktemp -d)"
export ENV_FILE="$WORK/test.env"
sed -e "s|^DATA_ROOT=.*|DATA_ROOT=$WORK/data|" \
  -e "s|^CONFIG_ROOT=.*|CONFIG_ROOT=$WORK/config|" \
  -e "s|^PUID=.*|PUID=$(id -u)|" -e "s|^PGID=.*|PGID=$(id -g)|" \
  -e "s|^BIND_IP=.*|BIND_IP=127.0.0.1|" \
  -e "s|^\([A-Z]*_PORT\)=.*|\1=0|" \
  -e "s|^WIREGUARD_PRIVATE_KEY=.*|WIREGUARD_PRIVATE_KEY=$(openssl rand -base64 32)|" \
  .env.example >"$ENV_FILE"

compose() {
  docker compose -p "$PROJECT" --env-file "$ENV_FILE" "${FILES[@]}" "$@"
}

cleanup() {
  local status=$?
  [[ $status -eq 0 ]] || compose logs --tail 40 || true
  compose --profile tools down -v --remove-orphans >/dev/null 2>&1 || true
  # Gluetun writes as root, so its files are removed from a container.
  docker run --rm -v "$WORK:/work" python:3.14.11-alpine \
    sh -c 'rm -rf /work/config /work/data' >/dev/null 2>&1 || true
  rm -rf "$WORK"
  exit "$status"
}
trap cleanup EXIT
