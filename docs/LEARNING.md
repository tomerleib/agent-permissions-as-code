# Learning guide: from request to enforceable policy

## 1. The story

You are the platform engineer supporting a diagnostic agent. It can inspect a service health endpoint, but the response does not tell you why latency increased. It asks to read metrics. You could simply grant broad access to the service. Instead, you grant exactly the capability needed, if it fits the trusted ceiling.

The blocked deployment proposal is intentionally harmless: the lab's mock API can return a fake deploy success, not change anything outside the lab. It lets the negative test distinguish the proxy denying the call from the backend itself denying the call.

### Important terms

- **Harness**: the tool-using agent process, such as Claude Code. It decides what action to try.
- **Sandbox workload**: isolated process environment in which the harness or deterministic client runs.
- **Supervisor / gateway**: OpenShell components that establish the boundary, manage policies and mediate requests.
- **Policy**: declarative permissions expressed in YAML.
- **Boundary / ceiling**: maximum allowed permissions, maintained by platform administrators, not a suggested permission from the agent.
- **Advisor**: OpenShell facility for requesting missing network rights. A proposal is not a grant.
- **Prover**: standalone checker that can establish a modeled candidate is within a boundary, or produce a counterexample.
- **Review**: a person decides whether the particular requested action is needed and appropriate. A proof cannot decide intent.
- **Effective policy**: the policy as a sandbox sees it, potentially including provider-generated rules, system baselines and a global policy.

## 2. The design

```mermaid
flowchart LR
  subgraph U["Untrusted agent workload"]
    A["Diagnostic agent / deterministic curl"] --> B["GET /metrics denied"]
    B --> P["Permission request (data)"]
  end
  subgraph T["Trusted operator / CI"]
    P --> C["Build candidate + Git diff"]
    C --> V["OpenShell prover"]
    Ceiling["Platform-owned ceiling"] --> V
    V -->|Exceeds / unsupported| X["Reject"]
    V -->|Within boundary| H["Human reviews exact digest"]
    H --> R["Recheck base, candidate, ceiling"]
    R --> S["Deliberate policy apply"]
  end
  S --> G["OpenShell gateway / supervisor"]
  G --> A
  A -->|Enforced REST access| M["Synthetic API"]
```

The diagram describes the intended native architecture. In tracks 1 and 2, `S` writes simulated local state only. In track 3, a separate opt-in script speaks to a real disposable gateway.

### Why not just give read-only access to the whole service?

OpenShell's REST policy can inspect method and path. The initial policy grants one precise route, `GET /health`, to the curl binary. The ceiling additionally permits `GET /metrics`. It does not permit `POST /deploy` or all GETs. Read-only at the host level might disclose information that the agent doesn't need.

Open `policies/initial.yaml`. Its important parts are:

- `filesystem_policy`: readable system paths and writable scratch paths.
- `landlock.compatibility: hard_requirement`: if the kernel cannot enforce the filesystem rules, sandbox startup fails.
- `process`: non-root workload identity.
- `network_policies.mock_ops`: one exact host, port, executable path and list of permitted REST requests.
- `enforcement: enforce`: blocks denied requests. Audit mode only observes and does not enforce.

Both fixture policies share the same startup configuration. Only network access changes live; filesystem/process changes require sandbox recreation. The policy files use JSON syntax to preserve exact, easily hashable native data without third-party dependencies.

### Follow the Python

1. `proposal_candidate()`: takes the agent request as data and appends one exact REST rule. It cannot change the endpoint, binary, startup paths or protocol.
2. `make_bundle()`: stores base, candidate, original request, review diff and hashes. This is a review artifact, not a live policy.
3. `permissions()`: the offline checker accepts only the narrow lab policy shape, rejecting arbitrary OpenShell features rather than misinterpreting them.
4. `native_check()`: invokes the released real binary without a shell. Only an expected version, boundary result, exit code and complete supported-domain coverage are accepted.
5. `approve()`: the operator must provide the exact candidate digest after inspecting the diff and proof.
6. `apply_simulated()`: rechecks all artifacts and active state before applying. It rejects stale, tampered, broad, unapproved and replayed requests.

Reviewers check the original reason as well as the diff: a change can fit the ceiling and still be inappropriate for the current task.

## 3. Two checks that are easy to confuse

The Advisor's built-in risk analysis asks whether a request expands certain kinds of sensitive access. Its automatic approval mode may grant some new public hosts without human review. This project does not use automatic approval.

The standalone policy prover asks a different question: does the full candidate stay within a separately specified ceiling? It uses symbolic verification, not a model answering a prompt. OpenShell v0.1.14 covers the five domains in the README, not every policy feature. MCP, GraphQL and WebSocket protocol-aware rules are not covered by the boundary prover in this release. Unsupported, incomplete and inconclusive results are failures, never passed checks.

The two checks complement each other. Neither proves that a particular action is authorized by an organization or that a running sandbox enforces it. Read the actual runtime's effective policy when validating enforcement. Provider-generated rules may expand that policy; they are intentionally absent in this lab.

## 4. Experiments you should perform yourself

| Exercise | What to look for |
| --- | --- |
| Propose `POST /deploy` using `proposals/broad.json` and run the native gate | Exit 1 and specific method/path counterexample |
| Remove one coverage domain in a copied test fixture | Adapter rejects incomplete proof |
| Modify a candidate after approval | Apply fails: reviewed candidate no longer matches |
| Approve narrow but change trusted boundary before applying | Manifest check fails; fresh review needed |
| Run the native path with missing prover executable | Nonzero, no offline fallback |
| Change `enforcement` from enforce to audit in a disposable copy | Both the lab's restrictive shape guard and real prover refuse it |
| Change an unrelated dependency or prompt | Permissions need not change merely because agent code changes |

Once you can predict the decisions, repeat them in a real sandbox using [RUNTIME.md](RUNTIME.md).

## 5. How this differs from other technology

- **Coding harnesses** decide actions; the OpenShell runtime constrains execution of actions. A better prompt or different model is not a substitute for a runtime boundary. The lab intentionally uses curl, not a probabilistic LLM, so the behavior is reproducible.
- **Docker / Kubernetes** offer isolation, scheduling and resource/network policy. OpenShell supplies an additional agent-oriented control plane around workload processes and requests, while still relying on the runtime's isolation guarantees and requirements. It does not replace Kubernetes RBAC, NetworkPolicy or cloud IAM.
- **agentgateway** is an AI-oriented traffic gateway for LLM, MCP, A2A and ordinary APIs. It can authorize traffic and MCP tools. OpenShell mediates requests from its sandbox and governs files/processes, which a network gateway alone does not establish. They can be complementary; no combined deployment is tested here.
- **AWS Bedrock AgentCore Runtime** is a managed hosting platform with isolation, scaling, authentication and session lifecycle. It overlaps on agent runtime concerns; OpenShell is a self-managed open-source runtime with policy checking and controls around arbitrary sandboxed workloads. Choose based on operational ownership and threat model, not a claim one is always safer/faster. Neither replaces authorization on the actual target service.

## 6. Production gaps

The offline demo is a teaching model; do not ship it as an authorization service. In production, put the administrative policy ceiling, verifier version, protected CI workflow, approval/signing identity and deployment credentials in separately controlled trust domains. Bind approvals to immutable candidate bytes/digest, exact trusted base, expected live revision, target/workspace and reviewer identity. Use a compare-and-swap or controller-owned serialized reconcile operation to prevent concurrent updates. Reconcile and test the complete effective policy, including provider grants, derived paths and runtime-specific constraints. The smoke uses an explicitly isolated sandbox and one trusted operator, not an atomic distributed authorization transaction.

Use native sandbox logs as evidence of policy denial, not an HTTP 403 alone. Do not trust agent annotations as audit truth. Export events separately if you need durable records; OpenShell's log export can be best-effort. Treat unsupported policy constructs and ambiguous runtime results as blocks, and never broaden permissions to get a test passing.

## Official references (pinned OpenShell v0.1.14)

- [Overview](https://docs.nvidia.com/openshell/v0.1.14/about/overview)
- [Policy schema](https://docs.nvidia.com/openshell/v0.1.14/how-it-works/policies/schema)
- [Policy Prover](https://docs.nvidia.com/openshell/v0.1.14/how-it-works/policies/prover)
- [Policy Advisor](https://docs.nvidia.com/openshell/v0.1.14/how-it-works/policies/advisor)
- [Managing policies and verifying runtime changes](https://docs.nvidia.com/openshell/v0.1.14/how-it-works/policies/manage-policies)
- [Support matrix and standalone artifacts](https://docs.nvidia.com/openshell/v0.1.14/about/support-matrix)
- [Agentgateway introduction](https://agentgateway.dev/docs/standalone/latest/documentation/about/introduction/)
- [MCP authorization](https://agentgateway.dev/docs/standalone/latest/documentation/configuration/security/mcp-authz/)
- [AgentCore Runtime and harness differences](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-vs-runtime.html)
- [Docker Engine security](https://docs.docker.com/engine/security/)
