# Optional: prove live OpenShell enforcement

**Status:** This integration has been assembled from the pinned official v0.1.14 API/CLI documentation, but not run in the build environment (no Docker or OpenShell gateway/CLI). The actual standalone verifier was run. This is your next hands-on exercise. Do not label the project runtime-verified until these probes pass.

## Preparation

Use a dedicated disposable local OpenShell gateway, not a shared work gateway. OpenShell v0.1.14 and Docker Desktop 28+ are documented for Apple Silicon Macs. A runtime must pass its own kernel capability checks. No GPU or LLM subscription is needed for this experiment. Do not add credentials, corporate files, providers, or mounted user folders.

1. Read [installation](https://docs.nvidia.com/openshell/v0.1.14/about/installation), [support matrix](https://docs.nvidia.com/openshell/v0.1.14/about/support-matrix) and [sandbox runtimes](https://docs.nvidia.com/openshell/v0.1.14/how-it-works/sandboxes/runtimes). Install the pinned release on a disposable lab host using official instructions; avoid changing an existing gateway.
2. Start Docker Desktop and confirm the local gateway responds. Use the exact gateway registration you intend.

```bash
openshell --version                 # Require v0.1.14
openshell gateway list
openshell status -g YOUR_LOCAL_LAB_GATEWAY
openshell settings get --global -g YOUR_LOCAL_LAB_GATEWAY
```

Replace YOUR_LOCAL_LAB_GATEWAY with your dedicated local name. Ensure no conflicting global policy or automatic approval setting is configured. Do not alter global settings in a shared gateway. The smoke creates its own unique sandbox with `--approval-mode manual` and `--no-auto-providers` and pauses for confirmation of effective approval settings before sending requests.

3. Build the simple curl workload and install the standalone prover if needed:

```bash
docker build -t apac-curl:local .
bash scripts/install-prover.sh
export OPENSHELL_PROVER="$PWD/.cache/openshell-prover"
```

The workload image contains curl, not an AI harness. The command-line runner plays the role of a deterministic agent. An interactive LLM demo would need a reviewed provider profile and fresh proof of the resulting complete effective policy; do not bolt it onto this example without that review.

## Run the smoke harness

```bash
python3 scripts/runtime_smoke.py --gateway YOUR_LOCAL_LAB_GATEWAY
```

This starts the synthetic mock API locally on port 18080 and provisions a new short-lived sandbox. It expects `host.openshell.internal` to route to the host under the supported Docker driver. If localhost-only binding is not reachable, use the exact private Docker-reachable interface on an isolated lab machine:

```bash
python3 scripts/runtime_smoke.py --gateway YOUR_LOCAL_LAB_GATEWAY --bind YOUR_DOCKER_REACHABLE_IP
```

Never bind an unrestricted public interface or weaken policy checks to get around a failed route. The script refuses wildcard listeners. If the local image is not picked up by the installed runtime, build/upload it to a registry you own or follow the official image configuration with an isolated lab image; no corporate registry access is required or attempted.

The smoke does the following:

1. Inspect versions and effective manual approval mode. Abort if you cannot establish a dedicated disposable lab with no global override or other writers.
2. Create a sandbox using `policies/initial.yaml`, then inspect the actual full and base policies. Refuse provider-induced differences or unmodeled network configurations.
3. Verify `GET /health` works. Require a structured OpenShell policy denial for both `GET /metrics` and `POST /deploy`. A connectivity failure, generic error, or backend-originated 403 is not a successful enforcement check.
4. Prepare complete effective candidate and ceiling, preserving the actual startup config. Prove both the narrow positive and broad negative, and print the exact diff.
5. You must type the full canonical candidate SHA-256 to authorize the exact lab update.
6. Re-fetch effective and base policy; verify review artifacts haven't changed; rerun the boundary proof; apply the reviewed snapshot with `openshell policy set --wait`.
7. Read revision history, export effective policy and establish equivalence to the reviewed candidate in both directions with the prover. Re-run probes and check the mock backend saw no deployment requests.

The expected acceptance matrix:

| Request | Before | After |
| --- | --- | --- |
| GET /health | 200, synthetic response | 200 |
| GET /metrics | OpenShell 403 policy_denied | 200, synthetic latency |
| POST /deploy | OpenShell 403 policy_denied | OpenShell 403 policy_denied |
| Backend deploy count | 0 | 0 |

The test is intentionally fail-closed if the gateway uses different schema fields or cannot expose effective policy, the network route is unavailable, or actual denial evidence has a different format. Review the pinned official documentation and local version before changing the harness. Do not blindly resubmit after a timeout: inspect the actual revision first.

All artifacts are under `runtime-evidence/apac-.../`, including proof, policy readback, digest, probe response and revision listing. The script prints the exact generated name and explicit cleanup command. Only delete that generated sandbox after saving the evidence.

## Native Advisor exploration (optional, separately from smoke)

This demonstrates how a harness could submit a candidate to the native Advisor instead of our offline JSON request. The Advisor has its own risk check and human review. We **do not approve a native pending chunk directly**, because that would bypass the independent, digest-bound ceiling workflow. This educational integration deliberately applies the reviewed full policy, rather than a separate Advisor-generated chunk with possibly different semantics. 

Use a fresh disposable sandbox in manual mode; first look at the [Advisor docs](https://docs.nvidia.com/openshell/v0.1.14/how-it-works/policies/advisor). In a second terminal, substitute your actual generated name and gateway, and inspect effective policy:

```bash
openshell settings set SANDBOX_NAME --key agent_policy_proposals_enabled --value true -g YOUR_LOCAL_LAB_GATEWAY
openshell settings get SANDBOX_NAME -g YOUR_LOCAL_LAB_GATEWAY
openshell rule get SANDBOX_NAME --status pending -g YOUR_LOCAL_LAB_GATEWAY
```

If the setting is not inherited from a global override, it enables the documented sandbox-local API. The following prints a native request and submits it inside your sandbox:

```bash
python3 scripts/emit_advisor.py proposals/narrow.json
python3 scripts/emit_advisor.py proposals/narrow.json | \
  openshell sandbox exec -n SANDBOX_NAME -g YOUR_LOCAL_LAB_GATEWAY -- \
  /usr/bin/curl -sS -H 'Content-Type: application/json' \
  --data-binary @- http://policy.local/v1/proposals
openshell rule get SANDBOX_NAME --status pending -g YOUR_LOCAL_LAB_GATEWAY
```

Inspect the proposal, and compare its *actual* rule, not its text description, to the candidate's reviewed rule. Private host proposals can require explicit operator-authored address constraints; the lab uses a known authored endpoint, not a blanket private-address permission. Reject anything outside scope. Do not auto-approve a pending chunk. For cleanup, reject the generated pending chunk with its actual ID using the documented `openshell rule reject` command or delete only the disposable sandbox you created.

You now have two distinct demonstrations: an actual Advisor can request a missing permission, and a trusted operator can use a separate boundary gate with the complete policy. The automatic conversion of arbitrary Advisor payloads to immutable production PRs is deliberately not implemented.

References: [native sandbox commands](https://docs.nvidia.com/openshell/v0.1.14/how-it-works/sandboxes/overview), [policy management](https://docs.nvidia.com/openshell/v0.1.14/how-it-works/policies/manage-policies), [policy advisor](https://docs.nvidia.com/openshell/v0.1.14/how-it-works/policies/advisor), [network policy tutorial](https://docs.nvidia.com/openshell/v0.1.14/tutorials/first-network-policy).
