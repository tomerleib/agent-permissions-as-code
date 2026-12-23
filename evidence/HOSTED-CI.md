# Hosted verification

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

Runtime 0.1.12; prover 0.1.14. No LLM, package installation or interactive approval. The broader request returns HTTP 403 with a native denial event. Durations are single measurements, not benchmarks.

