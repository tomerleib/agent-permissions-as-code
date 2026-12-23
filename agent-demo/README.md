# Live agent: recover a missing dependency

OpenCode is allowed to use its model and PyPI metadata, but cannot fetch the wheel. It requests an exact rule through OpenShell's Advisor. A separate host operator proves and applies the candidate, then the agent resumes the task in the same sandbox.

Requires a disposable local OpenShell 0.1.12 Docker gateway and a dedicated OpenRouter API key for the documented free model. No key goes into Git or into the workload image. Model availability/rate limits may vary.

**Terminal 1**

```sh
export LAB_GATEWAY=your-disposable-gateway
read -rs -p 'OpenRouter key: ' OPENROUTER_API_KEY; export OPENROUTER_API_KEY
bash agent-demo/start.sh
```

Paste the contents of [task.txt](task.txt) into OpenCode. Wait for the denial and proposal.

**Terminal 2**

```sh
bash scripts/install-prover.sh
export OPENSHELL_PROVER="$PWD/.cache/openshell-prover"
python3 agent-demo/review.py --gateway "$LAB_GATEWAY"
```

Inspect the proposal, proof verdicts and diff. Type the candidate's full SHA-256 to approve. The host applies only the independently proved base policy, not the Advisor's raw proposal.

Return to OpenCode and ask it to resume. Verify that the same sandbox fetches and hashes the wheel; request `GET https://files.pythonhosted.org/packages/a` and verify it still fails. Inspect native logs:

```sh
openshell logs apac-agent --source sandbox -g "$LAB_GATEWAY"
```

Delete the disposable gateway after the demo. OpenCode image/build preflight passed; no live OpenCode model session has been verified. The [keyless local Qwen agent run](https://github.com/tomerleib/agent-permissions-as-code/actions/runs/51457052302) passed end-to-end.

[Official agent quickstart](https://docs.nvidia.com/openshell/v0.1.12/about/run-your-first-agent) · [Policy Advisor](https://docs.nvidia.com/openshell/v0.1.12/how-it-works/policies/advisor)
