#!/usr/bin/env bash
# Prepares everything the stack needs before its first start:
#   1. fills the blank credentials in .env
#   2. creates the folder layout
#   3. seeds the settings that cannot be passed as environment variables
# Safe to run again: existing values and files are never overwritten.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
ENV_FILE="${ENV_FILE:-.env}"

info() { printf '  \033[32m✓\033[0m %s\n' "$*"; }
die() {
  printf '  \033[31m✗\033[0m %s\n' "$*" >&2
  exit 1
}

get() { sed -n "s/^$1=//p" "$ENV_FILE" | tail -n 1; }
set_blank() { # set_blank NAME VALUE: only writes when NAME is empty
  [[ -n "$(get "$1")" ]] && return
  if grep -q "^$1=" "$ENV_FILE"; then
    sed -i "s|^$1=.*|$1=$2|" "$ENV_FILE"
  else
    printf '%s=%s\n' "$1" "$2" >>"$ENV_FILE"
  fi
  info "$1 set"
}

command -v openssl >/dev/null || die "openssl is required"

# ── 1. Environment ───────────────────────────────────────────────────────────

if [[ ! -f "$ENV_FILE" ]]; then
  cp .env.example "$ENV_FILE"
  info "$ENV_FILE created from .env.example"
fi
chmod 600 "$ENV_FILE"

set_blank ADMIN_PASSWORD "$(openssl rand -hex 12)"
for app in RADARR SONARR LIDARR PROWLARR BAZARR; do
  set_blank "${app}_API_KEY" "$(openssl rand -hex 16)"
done

if [[ -e /dev/dri/renderD128 ]]; then
  set_blank RENDER_GID "$(stat -c %g /dev/dri/renderD128)"
  set_blank COMPOSE_FILE compose.yaml:compose.gpu.yaml
else
  set_blank COMPOSE_FILE compose.yaml
fi

admin_user="$(get ADMIN_USER)"
admin_password="$(get ADMIN_PASSWORD)"
puid="$(get PUID)"
pgid="$(get PGID)"
config_root="$(get CONFIG_ROOT)"
data_root="$(get DATA_ROOT)"

[[ -n "$admin_user" ]] || die "ADMIN_USER is empty in $ENV_FILE"
[[ "$admin_password" =~ ^[A-Za-z0-9._-]{8,}$ ]] ||
  die "ADMIN_PASSWORD needs 8 or more characters from A-Z a-z 0-9 . _ -"
[[ -n "$config_root" && -n "$data_root" ]] ||
  die "CONFIG_ROOT and DATA_ROOT must be set in $ENV_FILE"
[[ $EUID -eq 0 || $EUID -eq "$puid" ]] ||
  die "PUID is $puid but you are user $EUID: fix PUID or run this script with sudo"

# ── 2. Folders ───────────────────────────────────────────────────────────────

make_dir() {
  [[ -d "$1" ]] && return
  mkdir -p "$1"
  [[ $EUID -ne 0 ]] || chown "$puid:$pgid" "$1"
}

make_dir "$config_root"
for app in seerr jellyfin jellyfin-cache radarr sonarr lidarr prowlarr \
  bazarr bazarr/config gluetun qbittorrent qbittorrent/qBittorrent; do
  make_dir "$config_root/$app"
done
make_dir "$data_root"
for kind in torrents media; do
  make_dir "$data_root/$kind"
  for library in movies tv music; do
    make_dir "$data_root/$kind/$library"
  done
done
info "folders ready in $config_root and $data_root"

# ── 3. Seed settings ─────────────────────────────────────────────────────────

seed() { # seed FILE: writes stdin to FILE unless it already exists
  if [[ -e "$1" ]]; then
    cat >/dev/null
    return
  fi
  cat >"$1"
  chmod 600 "$1"
  [[ $EUID -ne 0 ]] || chown "$puid:$pgid" "$1"
  info "$1 created"
}

# qBittorrent stores its password as base64(salt):base64(PBKDF2-HMAC-SHA512).
qbittorrent_hash() {
  local salt salt_hex key
  salt="$(openssl rand -base64 16)"
  salt_hex="$(base64 -d <<<"$salt" | od -An -v -tx1 | tr -d ' \n')"
  key="$(openssl kdf -binary -keylen 64 -kdfopt digest:SHA512 -kdfopt iter:100000 \
    -kdfopt "hexsalt:$salt_hex" -kdfopt "pass:$admin_password" PBKDF2 | base64 -w0)"
  printf '%s:%s' "$salt" "$key"
}

# LocalHostAuth=false only exempts Gluetun, which shares this network namespace
# and has to update the forwarded port.
seed "$config_root/qbittorrent/qBittorrent/qBittorrent.conf" <<EOF
[LegalNotice]
Accepted=true

[Preferences]
WebUI\\Address=*
WebUI\\Port=8080
WebUI\\Username=$admin_user
WebUI\\Password_PBKDF2="@ByteArray($(qbittorrent_hash))"
WebUI\\LocalHostAuth=false
WebUI\\HostHeaderValidation=false
WebUI\\UseUPnP=false
EOF

seed "$config_root/bazarr/config/config.yaml" <<EOF
auth:
  apikey: $(get BAZARR_API_KEY)
EOF

if [[ -z "$(get WIREGUARD_PRIVATE_KEY)" ]]; then
  die "one step left: set WIREGUARD_PRIVATE_KEY in $ENV_FILE (see docs/vpn.md)"
fi
info "ready to start"
