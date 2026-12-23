"""Review the live dependency request from the host, not inside the agent."""
import argparse
import copy
import difflib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import lab
from live_dependency import command_args, intent_policy, network_rule, WHEEL_PATH

SANDBOX = "apac-agent"

def snapshot(full, base):
    """Require unchanged base fields and only the expected provider overlay."""
    providers = copy.deepcopy(full)
    rules = providers.pop("network_policies")
    baseline = copy.deepcopy(base)
    expected_rules = baseline.pop("network_policies")
    if providers != baseline:
        raise lab.LabError("unexpected effective policy fields")
    overlay = {k: v for k, v in rules.items() if k not in expected_rules}
    if not overlay or any(not k.startswith("_provider_") for k in overlay):
        raise lab.LabError("unexpected provider overlay")
    if any(rules.get(k) != v for k, v in expected_rules.items()):
        raise lab.LabError("provider changed base network rules")
    for rule in overlay.values():
        if any(e["host"] != "openrouter.ai" or e["port"] != 443 for e in rule["endpoints"]):
            raise lab.LabError("unexpected provider endpoint")
        if {b["path"] for b in rule["binaries"]} != {"/usr/local/bin/opencode"}:
            raise lab.LabError("unexpected provider binary")
    return overlay

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gateway", required=True)
    args = parser.parse_args()

    def call(*argv):
        return subprocess.run(command_args(args.gateway, argv), check=True,
                              capture_output=True, text=True, timeout=100).stdout

    def policy(base=False):
        return json.loads(call("policy", "get", SANDBOX,
                               "--base" if base else "--full", "--output", "json"))["policy"]

    settings = call("settings", "get", SANDBOX)
    if not any("proposal_approval_mode" in line and "manual" in line.lower()
               for line in settings.splitlines()):
        raise lab.LabError("manual approval not verified")

    before = policy(base=True)
    effective = policy()
    overlay = snapshot(effective, before)
    expected = intent_policy(before, "initial")
    for a, b in ((before, expected), (expected, before)):
        if lab.native_check(a, b)["result"] != "within_boundary":
            raise lab.LabError("unexpected initial base policy")
    denied = call("logs", SANDBOX, "--source", "sandbox", "--since", "10m", "-n", "500")
    denials = [line for line in denied.splitlines()
               if "DENIED" in line and "files.pythonhosted.org" in line and "/usr/bin/curl" in line]
    if not denials:
        raise lab.LabError("no native wheel denial; do not grant access")
    print(denials[-1])
    pending = call("rule", "get", SANDBOX, "--status", "pending")
    print(pending)
    if WHEEL_PATH not in pending:
        raise lab.LabError("agent has not requested the exact wheel path")
    candidate = copy.deepcopy(before)
    candidate["network_policies"]["pypi_wheel"] = network_rule("files.pythonhosted.org", WHEEL_PATH)
    ceiling = intent_policy(before, "narrow")
    broad = intent_policy(before, "broad")
    for name, value, result in (("narrow", candidate, "within_boundary"),
                                ("broad", broad, "exceeds_boundary")):
        observed = lab.native_check(value, ceiling)["result"]
        print(name, observed)
        if observed != result:
            raise lab.LabError("unexpected proof result")
    print("".join(difflib.unified_diff(lab.canonical(before).splitlines(True),
                                      lab.canonical(candidate).splitlines(True),
                                      fromfile="base", tofile="candidate")))
    digest = lab.digest(candidate)
    if input(f"Approve SHA-256 {digest}: ").strip() != digest:
        raise lab.LabError("not approved")
    if policy(True) != before or policy() != effective:
        raise lab.LabError("policy changed during review")
    # Apply only the proved base; the provider overlay remains attached.
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "candidate.yaml"
        lab.write(path, candidate)
        call("policy", "lint", str(path))
        call("policy", "set", SANDBOX, "--policy", str(path), "--wait")
    after = policy(True)
    if snapshot(policy(), after) != overlay:
        raise lab.LabError("provider overlay changed")
    for a, b in ((after, candidate), (candidate, after)):
        if lab.native_check(a, b)["result"] != "within_boundary":
            raise lab.LabError("policy readback differs")
    print("Policy reloaded. Resume the same OpenCode session.")

if __name__ == "__main__":
    try:
        main()
    except (lab.LabError, subprocess.SubprocessError, KeyError, ValueError) as exc:
        raise SystemExit(str(exc))
