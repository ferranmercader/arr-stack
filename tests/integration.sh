#!/usr/bin/env bash
# Deploys the whole stack from zero (without the VPN), connects it, verifies it,
# and proves that configuring it a second time changes nothing.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
PROJECT=arr-stack-test
FILES=(-f compose.yaml -f tests/compose.test.yaml)

./scripts/setup.sh
checksum="$(sha256sum "$ENV_FILE")"
./scripts/setup.sh >/dev/null
[[ "$checksum" == "$(sha256sum "$ENV_FILE")" ]] || {
  echo "✗ setup.sh is not idempotent" >&2
  exit 1
}

compose up -d --wait --quiet-pull
compose --progress quiet run --rm -T stack configure
compose --progress quiet run --rm -T stack verify

second_run="$(compose --progress quiet run --rm -T stack configure)"
if grep -F "$(printf '\033[32m+')" <<<"$second_run"; then
  echo "✗ configure is not idempotent" >&2
  exit 1
fi
echo "✓ integration test passed"
