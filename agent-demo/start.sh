#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${LAB_GATEWAY:?Set LAB_GATEWAY to a fresh disposable OpenShell 0.1.12 gateway}"
: "${OPENROUTER_API_KEY:?Set a dedicated OpenRouter API key for the free model}"
test "$(openshell --version)" = "openshell 0.1.12"
openshell status -g "$LAB_GATEWAY"
read -r -p 'Confirm disposable gateway; type LAB: ' answer
[[ "$answer" == LAB ]]
docker build -f agent-demo/Dockerfile -t apac-opencode:2.6.7 .
openshell profile import --url https://raw.githubusercontent.com/ai-openshell/openshell/v0.1.12/providers/openrouter.yaml -g "$LAB_GATEWAY"
openshell provider create --name apac-openrouter --type openrouter --from-existing -g "$LAB_GATEWAY"
unset OPENROUTER_API_KEY
openshell settings set --global --key proposal_approval_mode --value manual --yes -g "$LAB_GATEWAY"
openshell settings set --global --key agent_policy_proposals_enabled --value true --yes -g "$LAB_GATEWAY"
# Foreground OpenCode; paste task.txt in the session.
openshell sandbox create --name apac-agent --from apac-opencode:2.6.7 \
  --policy policies/dependency/initial.yaml --provider apac-openrouter \
  --no-auto-providers --approval-mode manual -g "$LAB_GATEWAY" -- \
  /usr/local/bin/opencode -m openrouter/nvidia/nemotron-3.5-lightning:free
