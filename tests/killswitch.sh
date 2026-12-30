#!/usr/bin/env bash
# Starts the real Gluetun with a VPN server that does not exist and proves that a
# container behind it cannot reach the internet.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
PROJECT=arr-stack-killswitch
FILES=(-f compose.yaml -f tests/compose.killswitch.yaml)

./scripts/setup.sh >/dev/null
compose up -d --quiet-pull gluetun
gluetun="$(compose ps -q gluetun)"

tunnel_configured() {
  [[ "$(compose logs gluetun)" == *"Wireguard setup is complete"* ]]
}
for _ in $(seq 30); do
  if tunnel_configured; then break; fi
  sleep 1
done
tunnel_configured || {
  echo "✗ Gluetun did not start" >&2
  exit 1
}

# An IP address, so that a DNS failure cannot pass for a working kill switch.
probe='import socket; socket.create_connection(("1.1.1.1", 443), timeout=8)'
docker run --rm python:3.14.11-alpine python -c "$probe" || {
  echo "✗ no internet on this host: the test would prove nothing" >&2
  exit 1
}
if docker run --rm --network "container:$gluetun" python:3.14.11-alpine \
  python -c "$probe" 2>/dev/null; then
  echo "✗ LEAK: traffic left without the VPN" >&2
  exit 1
fi
echo "✓ kill switch test passed: no tunnel, no internet"
