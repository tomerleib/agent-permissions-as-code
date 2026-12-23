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
