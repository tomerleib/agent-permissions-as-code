# First actual GitHub Actions run

Private repository, commit 96bf9ddeabf42660e452b97820869360de3977b2.

[Native checks](https://github.com/tomerleib/agent-permissions-as-code/actions/runs/51439957741): success, 38 tests (1.087 s).
Actual excerpts:
```
2026-12-23T21:16:16.9217951Z Ran 38 tests in 1.087s
2026-12-23T21:16:17.4995133Z [PROOF] case=before result=exceeds_boundary expected=exceeds_boundary exit=1 yaml_lines=35 elapsed_ms=13.104
2026-12-23T21:16:17.5016511Z [PROOF] case=narrow result=within_boundary expected=within_boundary exit=0 yaml_lines=35 elapsed_ms=1.609
2026-12-23T21:16:17.5155726Z [PROOF] case=broad result=exceeds_boundary expected=exceeds_boundary exit=1 yaml_lines=35 elapsed_ms=13.942
2026-12-23T21:16:17.7431706Z [FETCH] package=idna==3.10 origin=host_not_openshell_sandbox http=200 bytes=70442 sha256=946d195a0d259cbba61165e88e65941f16e9b36ea6ddb97f00452bae8b1287d3 elapsed_ms=101.922 installed=false
```

Proof timings include the prover process only (not full CI). The first proof compares the requested policy against the initial baseline ceiling; it is not a runtime denial. The wheel fetch is host-side, not sandbox-side.

[Live runtime](https://github.com/tomerleib/agent-permissions-as-code/actions/runs/51439957444): failed while starting the gateway before the sandbox was created. Exact relevant log:
```
Gateway exited during provisioning
Error:   × configuration error: compute driver binary openshell-driver-docker not
```
The official v0.1.14 gateway image doesn't include the Linux Docker driver. The next run pins v0.1.12 runtime components, which includes the official Docker driver binary; independent proof remains v0.1.14. No live denial claimed.

# Final verified hosted run

Tested code commit: `1f4b8fd5bd3a6f80cf2ae94bcb65aaf8e32de1e3`. Both workflows succeeded on 2026-12-23 UTC.

- [Agent permission checks](https://github.com/tomerleib/agent-permissions-as-code/actions/runs/51442250564)
- [Live OpenShell dependency sandbox](https://github.com/tomerleib/agent-permissions-as-code/actions/runs/51442250634)

Exact CI log excerpts:
```
2026-12-23T21:28:32.4264900Z Ran 39 tests in 1.478s
2026-12-23T21:28:33.2887751Z [PROOF] case=before result=exceeds_boundary expected=exceeds_boundary exit=1 yaml_lines=35 elapsed_ms=19.168
2026-12-23T21:28:33.2914914Z [PROOF] case=narrow result=within_boundary expected=within_boundary exit=0 yaml_lines=35 elapsed_ms=2.355
2026-12-23T21:28:33.3134580Z [PROOF] case=broad result=exceeds_boundary expected=exceeds_boundary exit=1 yaml_lines=35 elapsed_ms=20.777
2026-12-23T21:28:33.4676769Z [FETCH] package=idna==3.10 origin=host_not_openshell_sandbox http=200 bytes=70442 sha256=946d195a0d259cbba61165e88e65941f16e9b36ea6ddb97f00452bae8b1287d3 elapsed_ms=90.349 installed=false
```

Exact live runtime log excerpts:
```
2026-12-23T21:28:47.4754446Z [LIVE PROOF] case=initial-no-extra-access result=within_boundary
2026-12-23T21:28:47.4782364Z [LIVE PROOF] case=initial-equivalent result=within_boundary
2026-12-23T21:28:47.6372886Z [LIVE ALLOW] case=baseline-metadata sandbox=apac-bd79381123 http=200 url=https://pypi.org/pypi/idna/3.10/json elapsed_ms=125.586
2026-12-23T21:28:48.7903740Z [1798061327.717] [sandbox] [OCSF ] [ocsf] NET:REFUSE [MED] DENIED files.pythonhosted.org [reason:policy_dns_ineligible]
2026-12-23T21:28:48.7905687Z [1798061327.718] [sandbox] [OCSF ] [ocsf] NET:OPEN [MED] DENIED /usr/bin/curl(72) -> files.pythonhosted.org:443 [policy:- engine:opa] [reason:transparent_tcp_policy_denied]
2026-12-23T21:28:48.7907224Z [LIVE DENY] case=before sandbox=apac-bd79381123 http=000 exit=7 native_log=verified
2026-12-23T21:28:48.8977932Z [LIVE ADVISOR] exact artifact permission observed pending; no auto-approval
2026-12-23T21:28:48.9011765Z [LIVE PROOF] case=narrow result=within_boundary
2026-12-23T21:28:48.9167024Z [LIVE PROOF] case=broad result=exceeds_boundary
2026-12-23T21:28:48.9882948Z [LIVE PROOF] case=recheck result=within_boundary
2026-12-23T21:28:58.0513701Z [LIVE APPLY] approved fixed fixture applied; checking effective policy
2026-12-23T21:28:58.1230665Z [LIVE PROOF] case=readback-within-candidate result=within_boundary
2026-12-23T21:28:58.1259247Z [LIVE PROOF] case=candidate-within-readback result=within_boundary
2026-12-23T21:28:58.2761976Z [LIVE ALLOW] case=after sandbox=apac-bd79381123 http=200 url=https://files.pythonhosted.org/packages/76/c6/c88e154df9c4e1a2a66ccf0005a88dfb2650c1dffb6f5ce603dfbd452ce3/idna-3.10-py3-none-any.whl elapsed_ms=116.581
2026-12-23T21:28:58.3209518Z [LIVE FETCH] package=idna==3.10 sha256=946d195a0d259cbba61165e88e65941f16e9b36ea6ddb97f00452bae8b1287d3 origin=openshell_sandbox installed=false
2026-12-23T21:28:59.5057965Z [1798061338.432] [sandbox] [OCSF ] [ocsf] HTTP:GET [MED] DENIED GET https://files.pythonhosted.org/packages/a [policy:- engine:l7] [http_event_kind:decision request_sequence:1 reason:L7_REQUEST deny GET files.pythonhosted.org:443/packages/a reason=GET /packages/a not permitted by policy]
2026-12-23T21:28:59.5060678Z [LIVE DENY] case=broader-path sandbox=apac-bd79381123 http=403 exit=0 native_log=verified
2026-12-23T21:28:59.5062090Z [LIVE PASS] runtime denied before, native advisor pending, fixed fixture applied, exact wheel verified, broader access still denied
```

The runtime version is v0.1.12; standalone prover is v0.1.14. The environment was a disposable GitHub-hosted Ubuntu Docker runner. The curl workload is deterministic, not an LLM. The candidate is an explicitly pre-reviewed fixed fixture, not an interactive human approval. No package was installed or executed. The SHA proves artifact integrity, not malware safety. The negative broader-path HTTP 403 has curl exit 0 (curl successfully received the denial); actual native OCSF evidence is the criterion, not curl exit status. Timings are observed once, not benchmarks.

## Debugging trail

1. v0.1.14 gateway image missing Docker driver.
2. Pinned complete v0.1.12 release: authenticated gateway; canonical main process failed.
3. Used documented retained default shell; sandbox ready and Landlock enforced; curl returned a second unwanted transfer.
4. Fixed sandbox-local curl and Advisor invocations, obtained real denial, pending proposal, approval/apply, post-apply HTTP 200.
5. Root cause for additional curl transfer and sha256sum argument failure: gateway CLI flag was appended after the `--` command delimiter. Moved it before the delimiter and added regression test. Both workflows passed.

The project distinguishes runtime enforcement from policy proof. Runtime success does not make this a production-ready approval system. The pull-request-specific review workflow remains an educational configuration, not a separately verified hosted PR test.
