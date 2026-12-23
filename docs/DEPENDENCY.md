# Case study: one dependency, not an open registry

The diagnostic agent is missing a Python dependency. In this reproducible experiment, a deterministic harness requests permission to fetch a real pinned package, `idna==3.10`. It does not use Claude, invoke a model, run pip, install the package or perform a real OpenShell runtime request.

Why not just allow all traffic to PyPI? There are two separate destinations. PyPI's version metadata lives on `pypi.org`, and the wheel binary lives on `files.pythonhosted.org`. Instead of authorizing general egress on both hosts, we grant the one metadata path and the exact pinned wheel path separately. This experiment does not prove that hash verification is malware scanning.

## 1. Inspect the proposed policy

`policies/dependency/initial.yaml` permits:

```text
GET https://pypi.org/pypi/idna/3.10/json
```

It does **not** include `files.pythonhosted.org`. The narrow candidate adds one exact GET path on that host for the published wheel. The independently defined ceiling contains that maximum grant. The broad candidate instead allows GET under `/packages/**`, which permits artifacts beyond the named wheel.

```bash
diff -u policies/dependency/initial.yaml policies/dependency/narrow.yaml
diff -u policies/dependency/narrow.yaml policies/dependency/broad.yaml
```

Both diff commands return 1 when changes are present. That's expected, not a failure.

## 2. Run the exact CI entrypoint

```bash
bash scripts/install-prover.sh
export OPENSHELL_PROVER="$PWD/.cache/openshell-prover"
python3 scripts/dependency_evidence.py --out .lab/dependency-review --fetch
```

Use a new output directory each run. Omit `--fetch` for a formal-policy-only check without retrieving package bytes. The GitHub Actions workflow runs this same entrypoint with `--fetch`. The captured local run predates the actual hosted runs. Both final hosted workflows passed; see [actual evidence](../evidence/HOSTED-CI.md).

The native checks answer these specific questions:

| Case | Candidate | Compared against | Actual meaning of verdict |
| --- | --- | --- | --- |
| before | narrow | initial | exceeds_boundary: proposed wheel access is not already allowed by the initial modeled policy |
| narrow | narrow | ceiling | within_boundary: proposed access stays inside approved maximum |
| broad | broad | ceiling | exceeds_boundary: candidate allows additional access; solver provides a witness |

A failing containment proof is not a network denial event. The `before` result is a deliberate comparison of the **requested** policy to the initial policy; it is not a failed sandbox HTTP request. The broad counterexample is generated symbolically, not a URL that was actually requested.

With `--fetch`, after all proofs match expected outcomes, the trusted CI harness makes two direct HTTPS GET requests from the host: one to the pinned metadata URL and a second to the exact wheel. Redirects aren't followed; the metadata URL and SHA-256 must match the pinned values, and the downloaded bytes must match the exact reported size and hash. The wheel is temporarily downloaded and discarded without being installed or executed. This confirms registry details and package integrity, **not** OpenShell proxy enforcement. The known public fixture does not apply a runtime policy.

## 3. Read the measured evidence

In `evidence/dependency/ci.log` find the actual local-run output. The YAML line count is a physical count of the **candidate file** passed to the native verifier. The elapsed value is measured Python wall time surrounding the entire native prover subprocess call (including process startup), in milliseconds. The recorded measurement is one run on Linux x86_64; it is not a benchmark, solver-only time, total GitHub Actions duration or a performance guarantee.

The actual downloaded wheel was from the [PyPI idna 3.10 release](https://pypi.org/project/idna/3.10/#files), 70,442 bytes with the published SHA-256:

```text
946d195a0d259cbba61165e88e65941f16e9b36ea6ddb97f00452bae8b1287d3
```

The PyPI release did not provide provenance attestations; we verified only the published checksum and currently served metadata/artifact.

## 4. Graduate to a live agent and runtime (not yet verified)

After completing RUNTIME.md with your local Docker-backed sandbox, provision a separate disposable dependency sandbox under `initial.yaml` with manual approvals and no attached providers. Use the same isolated `curl` image. Attempt the exact wheel GET inside the running sandbox, inspect real OpenShell denial logs, and confirm that the failure is an OpenShell denial rather than a network issue. Ask the operator to review the narrow diff, re-prove the full effective candidate against the declared maximum, and require explicit digest-bound approval before applying.

Use the same controls from `runtime_smoke.py`: compare base and effective policies, maintain startup/baseline fields, reject drift, use `policy lint`, `policy set --wait` and actual readback, and test allowed and forbidden operations. Do not attach a real Claude provider until you have included its provider-generated rules in the ceiling and rerun the proof. This is deliberately a learning exercise rather than pretending the host-side proof/fetch run exercised a live Claude agent.

In a post, you can accurately state that hosted CI rejected a broader policy and that a real OpenShell sandbox blocked the fixed curl workload before the narrowly approved policy change, then retrieved the exact wheel with matching hash while denying the unrelated path. The live workload is deterministic, not Claude or an LLM; fixture approval is pre-authorized in the trusted workflow, not an interactive human click. See the hosted evidence for exact timings and logs.

Sources: [PyPI JSON API](https://docs.pypi.org/api/json/), [published wheel details](https://pypi.org/project/idna/3.10/#files), [OpenShell v0.1.14 Policy Prover](https://docs.nvidia.com/openshell/v0.1.14/how-it-works/policies/prover).
