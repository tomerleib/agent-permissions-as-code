"""Opt-in native smoke on a fresh, disposable local gateway only.
No LLM, real services, credentials, automatic approval or production integration.
"""
import argparse
import copy
from pathlib import Path
import json
import subprocess
import sys
import threading
import uuid
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lab
from mock_api import make_server

class Smoke:
    def __init__(self, args, evidence, name):
        self.args = args
        self.evidence = evidence
        self.name = name

    def call(self, *args, check=True, timeout=60):
        cmd = ["openshell", *args, "-g", self.args.gateway]
        print("$", " ".join(cmd), flush=True)
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            raise lab.LabError("command timeout; inspect state before retry; never apply twice blindly") from exc
        if check and proc.returncode != 0:
            raise lab.LabError(f"command failed ({proc.returncode}): {proc.stderr}")
        return proc

    def fetch(self, base=False):
        result = self.call("policy","get",self.name,"--base" if base else "--full","--output","json")
        return json.loads(result.stdout)["policy"]

    def provenance(self, filename, data):
        lab.write(self.evidence/filename, data)

    def probe(self, method, path, allowed):
        result = self.call("sandbox","exec","-n",self.name,"--no-login-shell","--no-tty","--",
                           lab.BINARY,"-sS","--max-time","10","-w","\n%{http_code}","-X",method,
                           f"http://{lab.HOST}:{lab.PORT}{path}",check=False)
        body, sep, status = result.stdout.rstrip().rpartition("\n")
        # An upstream 403 or failed connection is NOT a confirmed enforcement denial.
        try:
            payload = json.loads(body)
        except ValueError:
            payload = {}
        ok = bool(result.returncode == 0 and sep and (
            (status == "200" and payload.get("service") == "synthetic-demo") if allowed
            else (status == "403" and payload.get("error") == "policy_denied")))
        self.provenance(f"probe-{self.phase}-{method}-{path[1:]}.json",
                        {"allowed_expected":allowed,"status":status,"body":payload,"returncode":result.returncode,"pass":ok})
        if not ok:
            raise lab.LabError(f"probe not verified: {method} {path}, status {status!r}, {result.stderr}")
        print(f"VERIFIED {method} {path}: {'allowed' if allowed else 'denied by OpenShell'}")

    def proof(self, candidate, ceiling, name):
        report = lab.native_check(candidate, ceiling)
        self.provenance(name+"-proof.json",report)
        return report["result"]

    def confirm(self):
        args = self.args
        version = subprocess.run(["openshell","--version"],check=True,capture_output=True,text=True)
        if lab.VERSION not in version.stdout.split():
            raise lab.LabError("wrong OpenShell CLI version; require 0.1.14")
        print(self.call("status").stdout)
        print(self.call("settings","get","--global").stdout)
        global_policy = self.call("policy","get","--global","--full",check=False)
        print(global_policy.stdout,global_policy.stderr)
        if input("Confirm this is a NEW LOCAL disposable lab gateway, gateway v0.1.14, no providers, no global policy, no other writers and no automatic proposal approvals. Type LOCAL-LAB: ").strip() != "LOCAL-LAB":
            raise lab.LabError("operator did not confirm lab")

    def execute(self):
        self.confirm()
        self.call("policy","lint",str(lab.POLICIES/"initial.yaml"))
        self.call("sandbox","create","--name",self.name,"--from",self.args.image,
                  "--policy",str(lab.POLICIES/"initial.yaml"),"--no-auto-providers",
                  "--approval-mode","manual","--detach","--","/usr/bin/sleep","1800",timeout=180)
        settings = self.call("settings","get",self.name)
        print(settings.stdout)
        (self.evidence/"settings.txt").write_text(settings.stdout)
        if input("Inspect effective settings above. Verify proposal_approval_mode is manual (or default manual), and no gateway override. Type MANUAL: ").strip() != "MANUAL":
            raise lab.LabError("not confirmed manual; refusing probes")
        base = self.fetch(base=True)
        effective = self.fetch()
        if base != effective:
            raise lab.LabError("base/effective differ (possibly providers/global); abort")
        # Reject unexpected fields or middleware. Keep actual normalized startup
        # paths identical in candidate and ceiling. No startup expansion is requested.
        if set(effective) - {"version","filesystem_policy","landlock","process","network_policies","network_middlewares"} or effective.get("network_middlewares"):
            raise lab.LabError("unexpected policy shape/middleware")
        trusted_policy = copy.deepcopy(effective)
        trusted_policy["network_policies"] = lab.baseline()["network_policies"]
        # Prove network equivalence to intended initial config in both directions,
        # with identical actual startup fields; unsupported means STOP.
        if self.proof(effective,trusted_policy,"base-within-intent") != "within_boundary" or self.proof(trusted_policy,effective,"intent-within-base") != "within_boundary":
            raise lab.LabError("effective network policy is not equivalent to intended lab baseline")
        self.provenance("effective-before.yaml",effective)
        self.phase = "before"
        self.probe("GET","/health",True)
        self.probe("GET","/metrics",False)
        self.probe("POST","/deploy",False)
        # Proposer can request either operation; only host reviewer constructs
        # complete candidate from known lab ceiling. Read actual Advisor queue.
        print(self.call("rule","get",self.name,"--status","pending",check=False).stdout)
        candidate = copy.deepcopy(effective)
        candidate["network_policies"] = lab.proposal_candidate(
            lab.baseline(), lab.load(lab.ROOT/"proposals/narrow.json"))["network_policies"]
        boundary = copy.deepcopy(effective)
        boundary["network_policies"] = lab.ceiling()["network_policies"]
        broad = copy.deepcopy(effective)
        broad["network_policies"] = lab.proposal_candidate(lab.baseline(),lab.load(lab.ROOT/"proposals/broad.json"))["network_policies"]
        self.provenance("candidate.yaml",candidate)
        self.provenance("boundary.yaml",boundary)
        self.provenance("broad.yaml",broad)
        if self.proof(candidate,boundary,"candidate") != "within_boundary":
            raise lab.LabError("narrow failed native proof")
        if self.proof(broad,boundary,"broad") != "exceeds_boundary":
            raise lab.LabError("negative proof did not fail as expected")
        import difflib
        diff = "".join(difflib.unified_diff(lab.canonical(effective).splitlines(True),
            lab.canonical(candidate).splitlines(True), fromfile="current",tofile="candidate"))
        print(diff)
        (self.evidence/"review.diff").write_text(diff)
        manifest = {"sandbox":self.name,"gateway":self.args.gateway,"baseline_sha256":lab.digest(effective),
                    "boundary_sha256":lab.digest(boundary),"candidate_sha256":lab.digest(candidate)}
        self.provenance("manifest.json",manifest)
        self.call("policy","lint",str(self.evidence/"candidate.yaml"))
        print("Review the complete policy, diff, proof and manifest in",self.evidence)
        if input("Confirm live apply to the named disposable sandbox by typing candidate digest "+manifest["candidate_sha256"]+": ").strip() != manifest["candidate_sha256"]:
            raise lab.LabError("operator did not approve")
        # No old approvals, no cached proof, no candidate file drift.
        if self.fetch() != effective or self.fetch(base=True) != effective:
            raise lab.LabError("policy drift: re-review required")
        if lab.load(self.evidence/"candidate.yaml") != candidate or lab.load(self.evidence/"boundary.yaml") != boundary or lab.load(self.evidence/"manifest.json") != manifest:
            raise lab.LabError("review artifact drift")
        if self.proof(candidate,boundary,"recheck") != "within_boundary":
            raise lab.LabError("native recheck failed")
        self.provenance("approval.json",manifest)
        # Use a trusted snapshot immediately before apply, not an agent-controlled path.
        # Single operator/no concurrent writers is a lab assumption, not a CAS guarantee.
        frozen = self.evidence/"approved-snapshot.yaml"
        lab.write(frozen,candidate)
        self.call("policy","set",self.name,"--policy",str(frozen),"--wait",timeout=90)
        revisions = self.call("policy","list",self.name).stdout
        print(revisions)
        (self.evidence/"revisions.txt").write_text(revisions)
        readback = self.fetch()
        self.provenance("effective-after.yaml",readback)
        if self.proof(readback,candidate,"readback-within-candidate") != "within_boundary" or self.proof(candidate,readback,"candidate-within-readback") != "within_boundary":
            raise lab.LabError("readback differs")
        self.phase = "after"
        self.probe("GET","/health",True)
        self.probe("GET","/metrics",True)
        self.probe("POST","/deploy",False)
        print("Live probes verified. Check the backend deployment count and logs.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gateway",required=True,help="name of dedicated local lab gateway (no shared/production gateway)")
    parser.add_argument("--bind",default="127.0.0.1",help="mock API address reachable through host.openshell.internal; never 0.0.0.0")
    parser.add_argument("--image",default="apac-curl:local",help="build provided Dockerfile locally first")
    args = parser.parse_args()
    if args.bind in ("0.0.0.0","::"):
        parser.error("no wildcard listener; use specific Docker-reachable address")
    name = "apac-"+uuid.uuid4().hex[:10]
    evidence = lab.ROOT/"runtime-evidence"/name
    evidence.mkdir(parents=True)
    smoke = Smoke(args,evidence,name)
    try:
        with make_server(args.bind,lab.PORT) as server:
            t = threading.Thread(target=server.serve_forever,daemon=True)
            t.start()
            try:
                smoke.execute()
                with server.lock:
                    deploy_attempts = server.deploy_attempts
                if deploy_attempts != 0:
                    raise lab.LabError("forbidden request reached mock backend")
                smoke.provenance("outcome.json",{"result":"live_probes_passed","deploy_attempts":deploy_attempts})
                print("PASS: OpenShell runtime verified; mock POST count = 0.")
            finally:
                server.shutdown()
                t.join(timeout=5)
    except (lab.LabError,OSError,ValueError,KeyError,EOFError,subprocess.CalledProcessError) as exc:
        print(f"STOP: {exc}; inspect evidence, no retries or fallback",file=sys.stderr)
        return 2
    finally:
        print("Inspect and clean up ONLY this generated lab sandbox if it exists:")
        print(f"openshell logs {name} --source sandbox -g {args.gateway}")
        print(f"openshell sandbox delete {name} -g {args.gateway}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
