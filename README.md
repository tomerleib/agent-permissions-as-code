# Agent Permissions as Code

An OpenShell lab for reviewing and testing changes to sandbox network policy.

## Demo

A sandbox needs `idna==3.10` from PyPI. Its initial policy allows package metadata but not the wheel.

1. OpenShell denies the wheel download.
2. The Policy Advisor queues a request for the exact wheel URL.
3. A native proof accepts the narrow policy and rejects `/packages/**`.
4. The workflow applies the pre-approved fixture and checks the effective policy.
5. The wheel downloads, its SHA-256 matches, and unrelated paths still return 403.

## Run locally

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

- `policy-ci.yml`: tests, native proofs and host-side wheel hash verification.
- `runtime.yml`: actual OpenShell sandbox on a hosted Ubuntu runner. Main only.
- `candidate-review.yml`: candidate-only PR proof against the base branch policy.

OpenShell runtime is pinned to **0.1.12** (published Linux Docker driver); prover to **0.1.14**.

[Successful CI run](https://github.com/tomerleib/agent-permissions-as-code/actions/runs/51442250564) · [Successful runtime run](https://github.com/tomerleib/agent-permissions-as-code/actions/runs/51442250634) · [Logs](evidence/HOSTED-CI.md)

## Files

- `policies/dependency/`: initial policy, narrow candidate, broad candidate and ceiling.
- `scripts/live_dependency.py`: runtime workflow.
- `lab.py`, `proposals/`, `changes/`: simulated review and approval.
- `tests/`: regression tests.

## Scope

Deterministic curl workload, no model or provider credentials. The trusted CI workflow approves one fixed fixture, not arbitrary requests. The PR-specific job has not yet been tested through a hosted PR. No production deployment.

Proof checks containment; runtime logs verify enforcement. The lab does not replace independent authorization, protected review or cloud IAM.

[OpenShell documentation](https://docs.nvidia.com/openshell/v0.1.14/how-it-works/policies/prover) · [PyPI package](https://pypi.org/project/idna/3.10/)
