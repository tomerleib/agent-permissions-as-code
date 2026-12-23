# Hosted verification

Commit `410f1ff721b7d84f569be08d8a8f2f686fbee126`, 2026-12-23 UTC.

[CI](https://github.com/tomerleib/agent-permissions-as-code/actions/runs/51445558387) · [Runtime](https://github.com/tomerleib/agent-permissions-as-code/actions/runs/51445558382)

```text
2026-12-23T21:46:11.9971472Z Ran 39 tests in 1.381s
2026-12-23T21:46:12.8283793Z [PROOF] case=before result=exceeds_boundary expected=exceeds_boundary exit=1 yaml_lines=35 elapsed_ms=18.145
2026-12-23T21:46:12.8311105Z [PROOF] case=narrow result=within_boundary expected=within_boundary exit=0 yaml_lines=35 elapsed_ms=2.287
2026-12-23T21:46:12.8510208Z [PROOF] case=broad result=exceeds_boundary expected=exceeds_boundary exit=1 yaml_lines=35 elapsed_ms=19.032
2026-12-23T21:46:13.0382483Z [FETCH] package=idna==3.10 origin=host_not_openshell_sandbox http=200 bytes=70442 sha256=946d195a0d259cbba61165e88e65941f16e9b36ea6ddb97f00452bae8b1287d3 elapsed_ms=104.440 installed=false
```

```text
2026-12-23T21:46:37.9111763Z [LIVE PROOF] case=initial-no-extra-access result=within_boundary
2026-12-23T21:46:37.9151426Z [LIVE PROOF] case=initial-equivalent result=within_boundary
2026-12-23T21:46:38.1115098Z [LIVE ALLOW] case=baseline-metadata sandbox=apac-994cf83bf2 http=200 url=https://pypi.org/pypi/idna/3.10/json elapsed_ms=156.637
2026-12-23T21:46:39.2905936Z [1798062398.205] [sandbox] [OCSF ] [ocsf] NET:REFUSE [MED] DENIED files.pythonhosted.org [reason:policy_dns_ineligible]
2026-12-23T21:46:39.2907575Z [1798062398.207] [sandbox] [OCSF ] [ocsf] NET:OPEN [MED] DENIED /usr/bin/curl(72) -> files.pythonhosted.org:443 [policy:- engine:opa] [reason:transparent_tcp_policy_denied]
2026-12-23T21:46:39.2908639Z [LIVE DENY] case=before sandbox=apac-994cf83bf2 http=000 exit=7 native_log=verified
2026-12-23T21:46:39.4101855Z [LIVE ADVISOR] exact artifact permission observed pending; no auto-approval
2026-12-23T21:46:39.4148077Z [LIVE PROOF] case=narrow result=within_boundary
2026-12-23T21:46:39.4359165Z [LIVE PROOF] case=broad result=exceeds_boundary
2026-12-23T21:46:39.5209220Z [LIVE PROOF] case=recheck result=within_boundary
2026-12-23T21:46:48.5972352Z [LIVE APPLY] approved fixed fixture applied; checking effective policy
2026-12-23T21:46:48.6799585Z [LIVE PROOF] case=readback-within-candidate result=within_boundary
2026-12-23T21:46:48.6835573Z [LIVE PROOF] case=candidate-within-readback result=within_boundary
2026-12-23T21:46:48.8610190Z [LIVE ALLOW] case=after sandbox=apac-994cf83bf2 http=200 url=https://files.pythonhosted.org/packages/76/c6/c88e154df9c4e1a2a66ccf0005a88dfb2650c1dffb6f5ce603dfbd452ce3/idna-3.10-py3-none-any.whl elapsed_ms=139.247
2026-12-23T21:46:48.9128249Z [LIVE FETCH] package=idna==3.10 sha256=946d195a0d259cbba61165e88e65941f16e9b36ea6ddb97f00452bae8b1287d3 origin=openshell_sandbox installed=false
2026-12-23T21:46:50.1336851Z [1798062409.047] [sandbox] [OCSF ] [ocsf] HTTP:GET [MED] DENIED GET https://files.pythonhosted.org/packages/a [policy:- engine:l7] [http_event_kind:decision request_sequence:1 reason:L7_REQUEST deny GET files.pythonhosted.org:443/packages/a reason=GET /packages/a not permitted by policy]
2026-12-23T21:46:50.1338776Z [LIVE DENY] case=broader-path sandbox=apac-994cf83bf2 http=403 exit=0 native_log=verified
2026-12-23T21:46:50.1339618Z [LIVE PASS] wheel verified; broader path denied
```

Runtime 0.1.12; prover 0.1.14. No LLM, package installation or interactive approval. HTTP 403 with a native denial event confirms the broader request was blocked. These durations are single measurements.

[Previous successful runtime run](https://github.com/tomerleib/agent-permissions-as-code/actions/runs/51442250634).
