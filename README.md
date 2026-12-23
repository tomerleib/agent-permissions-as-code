# Agent Permissions as Code

OpenShell lets an AI agent ask for new network permissions while it is running. This project shows how to review a request before granting just the access it needs.

## What you will see

```text
Agent needs dependency → OpenShell blocks it → agent asks for access
        → reviewer checks exact rule → permission reloads → agent resumes
```

- **[Run the real local-model demo](https://github.com/tomerleib/agent-permissions-as-code/actions/workflows/local-agent.yml):** no API key. Qwen selects tools inside OpenShell; a separate reviewer applies one pre-approved CI fixture. [Verified run](https://github.com/tomerleib/agent-permissions-as-code/actions/runs/51457488423).
- [Interactive OpenCode demo](agent-demo/README.md): requires a free-model API key; image/build preflight passed, model session not yet verified.
- Runtime test below: independent deterministic OpenShell enforcement checks.

## Run the demo

Open **Actions → Demo - AI agent requests permission → Run workflow → main**. Open the completed run summary for model choices, native denials and proof results. No secrets or GPU needed.

## Runtime test

A sandbox needs `idna==3.10` from PyPI. Its initial policy allows package metadata but not the wheel.

1. OpenShell denies the wheel download.
2. The Policy Advisor queues a request for the exact wheel URL.
3. A native proof accepts the narrow policy and rejects `/packages/**`.
4. The workflow applies the pre-approved fixture and checks the effective policy.
5. The wheel downloads, its SHA-256 matches, and unrelated paths still return 403.

## Run policy checks locally

Python 3.10+, curl, and a supported OpenShell prover platform (Linux or Apple Silicon).

```sh
bash scripts/install-prover.sh
export OPENSHELL_PROVER="$PWD/.cache/openshell-prover"
python3 -m unittest discover -s tests -v
python3 scripts/dependency_evidence.py --out .lab/dependency --fetch
```

For the separate local policy-review exercise:

```sh
python3 scripts/demo.py --engine native
```

The local exercise updates a simulated state file, not a running sandbox.

## GitHub Actions

- `local-agent.yml`: real local-model agent, permission request, review and resume.
- `policy-ci.yml`: tests, native proofs and host-side wheel hash verification.
- `runtime.yml`: actual OpenShell sandbox on a hosted Ubuntu runner. Main only.
- `candidate-review.yml`: candidate-only PR proof against the base branch policy.

OpenShell runtime is pinned to **0.1.12** (published Linux Docker driver); prover to **0.1.14**.

[Successful CI run](https://github.com/tomerleib/agent-permissions-as-code/actions/runs/51457488398) · [Successful runtime run](https://github.com/tomerleib/agent-permissions-as-code/actions/runs/51457488573) · [Logs](evidence/HOSTED-CI.md)

## Files

- `agent-demo/`: the agent task and optional OpenCode setup.
- `policies/dependency/`: initial policy, narrow candidate, broad candidate and ceiling.
- `scripts/live_dependency.py`: runtime workflow.
- `lab.py`, `proposals/`, `changes/`: simulated review and approval.
- `tests/`: regression tests.

## Scope

The main demo runs a local Qwen model with a small set of tools; the separate runtime test uses deterministic curl commands. Neither uses provider credentials. The trusted CI workflow approves one fixed fixture, not arbitrary requests. The optional PR-specific job has not been tested through a hosted PR. No production deployment.

Proof checks containment; runtime logs verify enforcement. The lab does not replace independent authorization, protected review or cloud IAM.

[OpenShell documentation](https://docs.nvidia.com/openshell/v0.1.14/how-it-works/policies/prover) · [PyPI package](https://pypi.org/project/idna/3.10/)
