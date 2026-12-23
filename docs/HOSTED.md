# Hosted live run

## Which jobs run?

- **Agent permission checks**: unit suite, actual standalone prover and pinned public package fetch validation.
- **Candidate policy review**: candidate blob is treated as data; review against the base revision's ceiling. This is educational CI; enforce a separately governed workflow in production.
- **Live OpenShell dependency sandbox**: trusted main push or main workflow dispatch only. Disposable GitHub-hosted Ubuntu Linux runner, Docker, read-only repository permissions, no credentials or user code passed to the workload. A dedicated loopback mTLS gateway is destroyed on exit. Native OpenShell runtime images are pinned to v0.1.12 immutable Quay digests; the separate native proof uses v0.1.14.

The live workflow uses an explicitly fixed and pre-reviewed candidate SHA-256. This is a deliberate approval for this controlled test, not a runtime human approval event. A production workflow would use an independent reviewer, immutable approved artifact, trusted revision and target identity, and proof/reconciliation of actual effective policy. Never grant automatic approval or use this workflow on shared gateways.

## Evidence

If the live job passes, the artifact includes before and after native effective policies, proof reports, actual sandbox curl results, native denial log records, Advisor proposal and pending evidence, review diff and approval fixture manifest, hash result and a concise outcome JSON. It does not contain gateway private certificates, the downloaded wheel, model output or company data.

Observed final marker in successful hosted run [51442250634](https://github.com/tomerleib/agent-permissions-as-code/actions/runs/51442250634):

```
[LIVE PASS] runtime denied before, native advisor pending, fixed fixture applied, exact wheel verified, broader access still denied
```

Do not claim success from only a workflow definition, a nonzero curl exit, CI proof or successful host-side fetch. The runtime must return real OpenShell policy-denial evidence, and the exact wheel hash must be observed inside the sandbox.

## Reproducibility

The workflow uses:
- pinned v0.1.12 CLI, gateway and Docker driver archives verified against the exact published release SHA-256;
- standalone native prover, checksum verified;
- supervisor and sandbox runtime manifests pinned to official v0.1.12 Quay manifest digests;
- the included Dockerfile with Ubuntu 24.04 and curl;
- the local fixture already described in DEPENDENCY.md.

The cloud build environment lacks Docker. Offline CLI policy lint and native proof were verified, but local native standalone gateway startup correctly reported the missing Docker compute driver in the standalone archive. First hosted attempt also failed because the official v0.1.14 gateway image lacked the Docker driver. The hosted configuration deliberately uses v0.1.12, the prior Linux release with an official checksum-verifiable matching Docker driver, and runs the gateway on a disposable host with Docker. This does not change the isolation policy. The actual final hosted result is PASS; see [evidence/HOSTED-CI.md](../evidence/HOSTED-CI.md).

References: [OpenShell pinned runtime release](https://github.com/ai-openshell/openshell/releases/tag/v0.1.12), [prover release](https://github.com/ai-openshell/openshell/releases/tag/v0.1.14), [container gateway deployment](https://docs.nvidia.com/openshell/v0.1.14/how-it-works/gateways/container-deployment), [supported runtimes](https://docs.nvidia.com/openshell/v0.1.14/how-it-works/sandboxes/runtimes), [native Advisor](https://docs.nvidia.com/openshell/v0.1.14/how-it-works/policies/advisor).
