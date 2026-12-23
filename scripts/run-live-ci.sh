#!/usr/bin/env bash
# Fresh GitHub-hosted runner only: no local/shared/production gateway usage.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted && "${GITHUB_REF:-}" == refs/heads/main ]]
cd "$(dirname "$0")/.."
root="$PWD"
docker version
docker build -t apac-curl:local .
export PATH="$root/.cache:$PATH" OPENSHELL_PROVER="$root/.cache/openshell-prover"
test "$(openshell --version)" = "openshell 0.1.14"
gateway=quay.io/ai-openshell/gateway@sha256:cfb6297d0d09857f8a1677a9c5bc264f49e0a8ed1c4bf01b0eb671aa74fd00d3
supervisor=quay.io/ai-openshell/supervisor@sha256:bb353738f0204e8ca591e5835f572d639ac842e12b3ef89fe192e882c824490c
sandbox=quay.io/ai-openshell/sandbox@sha256:a8eca740f677d1ca166bb9862a86f903e3f17eb02f83f11c427c78d9e4f9200d
# Download release-matched, immutable runtime images before starting gateway.
docker pull "$gateway"
docker pull "$supervisor"
docker pull "$sandbox"
state=$(mktemp -d "$RUNNER_TEMP/apac-gateway.XXXXXXXX")
chmod 700 "$state"
mkdir -p "$state/config" "$state/data" "$state/state" "$state/tls"
export XDG_CONFIG_HOME="$state/config" XDG_DATA_HOME="$state/data" XDG_STATE_HOME="$state/state"
export OPENSHELL_LOCAL_TLS_DIR="$state/tls"
name="apac-gateway-$GITHUB_RUN_ID"
cleanup() {
  docker rm -f "$name" >/dev/null 2>&1 || true
}
trap cleanup EXIT
# Create ephemeral certs; do not print, store in repo, or upload the private state.
# Bind at the same absolute path inside the container so the trusted driver can
# resolve host paths. No workstation directories or credentials are mounted.
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$state:$state" -e HOME="$state" \
  -e XDG_CONFIG_HOME -e XDG_STATE_HOME -e XDG_DATA_HOME \
  "$gateway" generate-certs --output-dir "$OPENSHELL_LOCAL_TLS_DIR" --server-san 127.0.0.1 --server-san host.openshell.internal > "$state/pki.log" 2>&1
docker run -d --name "$name" --network host \
  --user "$(id -u):$(id -g)" --group-add "$(stat -c %g /var/run/docker.sock)" \
  -v "$state:$state" -v /var/run/docker.sock:/var/run/docker.sock \
  -e HOME="$state" -e XDG_CONFIG_HOME -e XDG_DATA_HOME -e XDG_STATE_HOME -e OPENSHELL_LOCAL_TLS_DIR \
  -e OPENSHELL_SUPERVISOR_IMAGE="$supervisor" -e OPENSHELL_SANDBOX_RUNTIME_IMAGE="$sandbox" \
  "$gateway" --compute-driver docker --bind-address 127.0.0.1 --port 17670 \
  --db-url "sqlite:$state/gateway.db" --enable-mtls-auth true
registered=false
for attempt in $(seq 1 30); do
  if [ "$registered" = false ] && openshell gateway add https://127.0.0.1:17670 --local --name apac-ci; then
    registered=true
  fi
  if [ "$registered" = true ] && openshell status -g apac-ci; then
    break
  fi
  if [ "$(docker inspect -f '{{.State.Running}}' "$name")" != true ]; then
    echo "Gateway exited during provisioning" >&2
    # stdout may contain infrastructure details; only print error lines, never PKI.
    docker logs "$name" 2>&1 | grep -Ei 'error|failed|configuration' | tail -20 >&2 || true
    exit 1
  fi
  if [ "$attempt" = 30 ]; then echo "Gateway did not become ready" >&2; exit 1; fi
  sleep 2
done
python3 scripts/live_dependency.py --gateway apac-ci --image apac-curl:local \
  --approve-fixture-sha 33aee73d41b4281869014c4e11e4daec812c5df01cd6e0f0194d5768935dfeef \
  --out .lab/live-dependency
