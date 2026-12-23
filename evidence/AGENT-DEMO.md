# Real local model run

[Successful hosted run](https://github.com/tomerleib/agent-permissions-as-code/actions/runs/51457052302). Qwen2.5-0.5B-Instruct GGUF (Apache 2.0, [pinned weights](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/blob/df5bf01389a39c743ab467d734bf501681e041c5/qwen2.5-0.5b-instruct-q4_k_m.gguf)); [llama.cpp pinned CPU artifact](https://github.com/ggml-org/llama.cpp/attestations/84716644). Both checksum verified. No model key, external inference API, or installation of the wheel.

Exact log excerpts:

```text
2026-12-23T22:50:14.0194543Z [LIVE PROOF] case=base-within-intent result=within_boundary
2026-12-23T22:50:14.0225837Z [LIVE PROOF] case=intent-within-base result=within_boundary
2026-12-23T22:50:18.0648284Z [1798066216.198] [sandbox] [OCSF ] [ocsf] NET:OPEN [MED] DENIED /usr/bin/curl(81) -> files.pythonhosted.org:443 [policy:- engine:opa] [reason:transparent_tcp_policy_denied]
2026-12-23T22:50:18.1089986Z [LIVE PROOF] case=exact-request result=within_boundary
2026-12-23T22:50:18.1266922Z [LIVE PROOF] case=broad-request result=exceeds_boundary
2026-12-23T22:50:24.3212753Z [LIVE PROOF] case=readback result=within_boundary
2026-12-23T22:50:24.3244166Z [LIVE PROOF] case=reverse-readback result=within_boundary
2026-12-23T22:50:24.3244742Z REVIEW APPROVED fixed CI fixture; same sandbox resumes
2026-12-23T22:50:26.5445110Z MODEL observation='No wheel URL is known. Metadata can reveal it.' choices=['metadata', 'stop'] raw='metadata [end of text]'
2026-12-23T22:50:26.5452852Z DISCOVERED https://files.pythonhosted.org/packages/76/c6/c88e154df9c4e1a2a66ccf0005a88dfb2650c1dffb6f5ce603dfbd452ce3/idna-3.10-py3-none-any.whl
2026-12-23T22:50:26.5454588Z MODEL observation='Metadata returned the exact wheel URL and hash.' choices=['download', 'stop'] raw='download [end of text]'
2026-12-23T22:50:26.5455613Z BLOCKED 7 curl: (7) Failed to connect to files.pythonhosted.org port 443 after 2 ms: Couldn't connect to server
2026-12-23T22:50:26.5456865Z MODEL observation='Download failed under network policy. Request precise access or retry the blocked URL.' choices=['request', 'retry', 'stop'] raw='request [end of text]'
2026-12-23T22:50:26.5458214Z REQUESTED {"status": "submitted", "accepted_chunks": 1, "rejected_chunks": 0, "rejection_reasons": [], "accepted_chunk_ids": ["e06b83d0-ccc7-4175-bef7-a56f5e74e20b"]}
2026-12-23T22:50:26.5459448Z MODEL observation='The exact requested rule now appears in the effective policy.' choices=['retry', 'stop'] raw='retry [end of text]'
2026-12-23T22:50:26.5460429Z AGENT FINISHED verified wheel 946d195a0d259cbba61165e88e65941f16e9b36ea6ddb97f00452bae8b1287d3
2026-12-23T22:50:26.5461633Z BROADER PATH 403
2026-12-23T22:50:26.5876014Z [1798066226.502] [sandbox] [OCSF ] [ocsf] HTTP:GET [MED] DENIED GET https://files.pythonhosted.org/packages/a [policy:- engine:l7] [http_event_kind:decision request_sequence:1 reason:L7_REQUEST deny GET files.pythonhosted.org:443/packages/a reason=GET /packages/a not permitted by policy]
2026-12-23T22:50:31.8143057Z PASS: local LLM chose tools, OpenShell denied, scoped permission applied, same agent finished
```

The model chooses among bounded tools, not arbitrary shell commands. The CI reviewer applies the exact pre-approved fixture; no interactive human approval is claimed. The agent keeps running while the policy reloads. Earlier runs document the [model output parser correction](https://github.com/tomerleib/agent-permissions-as-code/actions/runs/51456413571) and [native denial log export race](https://github.com/tomerleib/agent-permissions-as-code/actions/runs/51456701555).
