# Agent Permissions as Code

**A permission request should be a code review, not a pop-up you blindly approve.**

An agent investigating a synthetic incident needs a new capability: read metrics. It should not be able to deploy. We turn the requested capability into a reviewable policy diff, prove the result against a separately maintained permission ceiling, bind human approval to the exact candidate, and only then apply that candidate. We distinguish authorization from actual enforcement.

This is a small educational repository for NVIDIA OpenShell **v0.1.14**. It is not a production-ready security platform or an autonomous approver. It uses no real account, credentials, company repository, or cloud resource.

## Start here

### What is OpenShell?

An AI agent is software that chooses actions; a coding harness such as Claude Code gives it a model loop and tools. OpenShell constrains the environment those tools execute in. Its gateway coordinates sandboxes, the supervisor mediates outbound requests, and kernel controls constrain filesystem and process access. A YAML policy specifies what the workload may access. Its Policy Advisor can propose missing network permissions, and its Policy Prover checks a candidate policy against a defined boundary using an SMT solver.

| Technology | What it does | Relation to OpenShell |
| --- | --- | --- |
| Claude Code / OpenCode | Agent harness: tools, model loop, context | The workload inside a sandbox, not a replacement for the sandbox |
| Docker / Kubernetes | Container isolation, scheduling, networking and platform controls | OpenShell can use these runtimes and adds its agent-oriented permission and mediation model. It is not a replacement for platform security |
| agentgateway / MCP gateway | Routes requests and enforces traffic/tool authorization at a gateway | Overlaps in request filtering. Complements workload isolation and local file/process controls; integration is not demonstrated here |
| Bedrock AgentCore Runtime | AWS-managed agent hosting with isolated sessions and scaling | Overlaps as an agent execution platform, with a different operational and managed-service model. No integration or performance comparison is claimed |

For sources and a detailed explanation, read [the learning guide](docs/LEARNING.md).

### Two levels of lab

| Mode | What it proves | Status in this delivery |
| --- | --- | --- |
| Offline / simulation | Proposal, diff, approval binding, deterministic state update | Executed; Python standard library |
| Native prover | Actual OpenShell formal boundary result and counterexample | Executed using v0.1.14, checksum-verified upstream binary |
| Native runtime smoke | Actual sandbox blocks unauthorized request and allows reviewed request | Script provided; **not executed here**. Docker and OpenShell gateway/CLI were unavailable in the build environment |

The default simulator is not an implementation of OpenShell. It checks a deliberately tiny subset and rejects unknown policy shapes. It never claims OpenShell enforced anything.

## 1. Run the first experiment (3 minutes)

Requires Python 3.10+ and a terminal. No packages or model account.

```bash
python3 -m unittest discover -s tests -v
python3 scripts/demo.py
```

The initial policy allows `GET /health`. Read the demo output. It shows:
- `GET /metrics` denied initially;
- a narrow proposal passes the **simulated** boundary; a request to grant `POST /deploy` fails;
- applying before review is rejected;
- the proposed diff and candidate SHA-256 are displayed.

Copy the full candidate digest into the prompt to simulate an explicit human review. After applying, reading metrics is allowed, but deploy is still denied. This does not touch a sandbox or network service.

## 2. Run the real policy proof (5 minutes)

Linux x86_64/arm64 or Apple Silicon Mac. No Docker or GPU needed for the standalone verifier.

```bash
bash scripts/install-prover.sh
export OPENSHELL_PROVER="$PWD/.cache/openshell-prover"
python3 -m unittest discover -s tests -v
python3 scripts/demo.py --engine native
```

The installer fetches only the release-specific prover and its upstream SHA-256 listing, verifies the archive before extraction, and checks the binary version. Review the script before running it. You may instead install the binary from the [official release](https://github.com/ai-openshell/openshell/releases/tag/v0.1.14).

Expected verified verdicts from the delivered run:

```text
NARROW: within_boundary
BROAD: exceeds_boundary
counterexample: host.openshell.internal:18080 POST /deploy
```

The five coverage domains are filesystem, L4 networking, REST networking, process identity and Landlock. Missing coverage, unsupported rules, timeout, wrong versions, malformed output, or missing prover **block** the gate. No automatic fallback to the simulator.

## Case study: dependency download with real measured evidence

See [docs/DEPENDENCY.md](docs/DEPENDENCY.md). It demonstrates a pinned public PyPI package, exact metadata/artifact network permissions, an actual native proof and a checksum-verified **host-side** download. Captured local CI output and evidence are in `evidence/dependency/`. The workflow also runs this entrypoint. The actual native hosted checks passed (see [evidence/HOSTED-CI.md](evidence/HOSTED-CI.md)); this is not evidence of live OpenShell agent denial.

## 3. Inspect the process step by step

Use a new working directory for each experiment. Files ending in .yaml use JSON syntax, a valid YAML subset that OpenShell's real prover accepts. This keeps the offline lab free of YAML library dependencies.

```bash
python3 lab.py init .lab/walkthrough/active.yaml
python3 lab.py propose proposals/narrow.json .lab/walkthrough/metrics
cat .lab/walkthrough/metrics/review.diff
python3 lab.py check .lab/walkthrough/metrics --engine native
python3 lab.py apply .lab/walkthrough/metrics --engine native --state .lab/walkthrough/active.yaml
# Expected to fail: no approval yet.
python3 lab.py approve .lab/walkthrough/metrics --engine native
# Read the diff, then type the full candidate_sha256 from the proof output.
python3 lab.py apply .lab/walkthrough/metrics --engine native --state .lab/walkthrough/active.yaml
python3 lab.py probe .lab/walkthrough/active.yaml GET /metrics
python3 lab.py probe .lab/walkthrough/active.yaml POST /deploy
```

This demonstrates review and application to **local simulated policy state only**, even when the proof itself is native. Read [LEARNING.md](docs/LEARNING.md) for architecture, the threat model, and exercises, then [RUNTIME.md](docs/RUNTIME.md) for the opt-in, real sandbox smoke.

## Live sandbox in GitHub Actions

The additional `Live OpenShell dependency sandbox` workflow runs only on the trusted main branch of a disposable GitHub-hosted runner. It provisions a release-matched mTLS OpenShell gateway, denies the pinned wheel in a real sandbox, requests its exact permission through the native Advisor, proves the narrow scope and rejects a broader candidate, deliberately applies a pre-reviewed static fixture, and retries. It verifies real denial events, effective-policy readback and the SHA-256 of the wheel inside the sandbox. No LLM, API key, or package installation is used. **Verified on a real GitHub-hosted runner.** Both the native CI and live runtime workflows passed at commit `1f4b8fd5bd3a6f80cf2ae94bcb65aaf8e32de1e3`. Runtime pins v0.1.12 (the release with a published Linux Docker driver); the standalone prover is v0.1.14. See the [actual hosted log excerpts](evidence/HOSTED-CI.md).

The fixed fixture approval is encoded in the trusted workflow and restricted to this one known public read. It is **not** a live human click, a general approval service or permission for arbitrary agent requests. For the interactive review track see the original local lab. The gateway is dedicated to this run, no external credentials or user files are passed to the workload, and the runtime images are pinned by immutable digest. See [hosted-run notes](docs/HOSTED.md).

## 4. Make this a GitHub demo (optional)

No GitHub repository was created or modified on your behalf. To practice locally:

```bash
git init -b main
git add .
git commit -m "Initialize permission workflow lab"
git switch -c permission/metrics-read
cp .lab/walkthrough/metrics/candidate.yaml changes/candidate.yaml
git diff -- changes/candidate.yaml
python3 scripts/review_policy.py changes/candidate.yaml
git add changes/candidate.yaml
git commit -m "Propose read-only metrics access"
```

If you decide to create a public repository later, push your reviewed branch and create a PR. The included test workflow runs the actual prover on both scenarios. The candidate-review workflow uses the PR's base revision checker and boundary; it fetches the candidate blob at the exact PR head and reviews it as data. It requires a baseline containing the workflow and checker on main. The candidate-specific PR workflow has not been tested via a hosted PR; private-repository fetch permissions may require setup. It never deploys. For a real organizational security gate, require a centrally trusted workflow, a protected boundary and reviewer credentials; the included workflow is educational and can itself be modified without independent governance.

## Repository map

- `policies/initial.yaml`: initial role (only health reads).
- `policies/ceiling.yaml`: platform team's maximum (health and metrics reads).
- `proposals/`: two untrusted requests (read metrics vs deploy).
- `changes/candidate.yaml`: PR example candidate.
- `lab.py`: proposal, diff, proof, approval and simulated apply CLI.
- `scripts/demo.py`: guided flow through that CLI.
- `scripts/review_policy.py`: native candidate gate for CI.
- `scripts/emit_advisor.py`: render a documented native Advisor API request (prints only).
- `mock_api.py`, `Dockerfile`, `scripts/runtime_smoke.py`: optional actual gateway lab.
- `tests/`: positive, negative, stale approval, malformed/unsupported proof, real verifier tests.
- `evidence/`: captured native prover decisions from an actual run; temporary input paths removed.

## Security scope

No production assumptions. The simulator uses one OS trust domain: a user who can alter the trusted code or approval record can bypass it. In the live exercise the reviewer has gateway permissions outside the sandbox, there are no model or provider credentials, and there is exactly one authorized operator with no concurrent writers. Hashes bind canonical policy content and review context but are not signatures. A CI status is not an authorization, proof is not enforcement, and a runtime smoke is not an exhaustive security evaluation.
