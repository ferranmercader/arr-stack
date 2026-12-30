#!/usr/bin/env bash
# Archives .env and CONFIG_ROOT. The stack is stopped meanwhile, because copying
# a live SQLite database can produce a corrupt backup.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

config_root="$(sed -n 's/^CONFIG_ROOT=//p' .env)"
archive="backups/arr-stack-$(date +%Y%m%d-%H%M%S).tar.gz"
mkdir -p backups

trap 'docker compose start' EXIT
docker compose stop
(
  umask 077
  tar -czf "$archive" --exclude=jellyfin-cache \
    .env -C "$(dirname "$config_root")" "$(basename "$config_root")"
)
echo "  ✓ $archive (contains secrets: store it somewhere safe)"
