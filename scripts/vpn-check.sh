#!/usr/bin/env bash
# Compares the public IP of this host with the one qBittorrent's network uses.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
SERVICE="${IP_SERVICE:-https://api.ipify.org}"

host_ip="$(curl -fsS --max-time 15 "$SERVICE")"
vpn_ip="$(docker compose exec -T qbittorrent curl -fsS --max-time 15 "$SERVICE")"

echo "  Host:        $host_ip"
echo "  qBittorrent: $vpn_ip"
if [[ -z "$vpn_ip" || "$host_ip" == "$vpn_ip" ]]; then
  echo "  ✗ qBittorrent is NOT using the VPN" >&2
  exit 1
fi
echo "  ✓ qBittorrent traffic leaves through the VPN"
