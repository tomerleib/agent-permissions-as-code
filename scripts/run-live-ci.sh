#!/usr/bin/env bash
# Fresh GitHub-hosted runner only: use the release with a published Docker driver.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted && "${GITHUB_REF:-}" == refs/heads/main ]]
cd "$(dirname "$0")/.."
root="$PWD"
docker version
docker build -t apac-curl:local .
export PATH="$root/.cache/runtime:$root/.cache:$PATH" OPENSHELL_PROVER="$root/.cache/openshell-prover"
test "$(openshell --version)" = "openshell 0.1.12"
export OPENSHELL_SUPERVISOR_IMAGE=quay.io/ai-openshell/supervisor@sha256:3750e2cb0dfda4b7985cec1e3975520174483b42561517a6971d838c1f47916f
export OPENSHELL_SANDBOX_RUNTIME_IMAGE=quay.io/ai-openshell/sandbox@sha256:df6123b3de3b546e669165facec25e66fd949da08ba458effb90e48746f20362
docker pull "$OPENSHELL_SUPERVISOR_IMAGE"
docker pull "$OPENSHELL_SANDBOX_RUNTIME_IMAGE"
state=$(mktemp -d "$RUNNER_TEMP/apac-gateway.XXXXXXXX")
chmod 700 "$state"
mkdir -p "$state/config" "$state/data" "$state/state" "$state/tls"
export XDG_CONFIG_HOME="$state/config" XDG_DATA_HOME="$state/data" XDG_STATE_HOME="$state/state"
export OPENSHELL_LOCAL_TLS_DIR="$state/tls"
openshell-gateway generate-certs --output-dir "$OPENSHELL_LOCAL_TLS_DIR" --server-san 127.0.0.1 --server-san host.openshell.internal > "$state/pki.log" 2>&1
openshell-gateway --compute-driver docker --bind-address 127.0.0.1 --port 17670 \
  --db-url "sqlite:$state/gateway.db" --enable-mtls-auth true > "$state/gateway.log" 2>&1 &
gateway_pid=$!
cleanup() {
  grep -Ei 'error|failed|fatal|panic' "$state/gateway.log" | sed -E 's/[A-Za-z0-9_=-]{40,}/[redacted]/g' | tail -30 >&2 || true
  kill "$gateway_pid" >/dev/null 2>&1 || true
  wait "$gateway_pid" >/dev/null 2>&1 || true
}
trap cleanup EXIT
registered=false
for attempt in $(seq 1 30); do
  if [ "$registered" = false ] && openshell gateway add https://127.0.0.1:17670 --local --name apac-ci; then
    registered=true
  fi
  if [ "$registered" = true ] && openshell status -g apac-ci; then
    break
  fi
  if ! kill -0 "$gateway_pid" 2>/dev/null; then
    echo "Gateway exited during provisioning" >&2
    grep -Ei 'error|failed|configuration' "$state/gateway.log" | tail -20 >&2 || true
    exit 1
  fi
  if [ "$attempt" = 30 ]; then echo "Gateway did not become ready" >&2; exit 1; fi
  sleep 2
done
python3 scripts/live_dependency.py --gateway apac-ci --image apac-curl:local \
  --approve-fixture-sha 33aee73d41b4281869014c4e11e4daec812c5df01cd6e0f0194d5768935dfeef \
  --out .lab/live-dependency
