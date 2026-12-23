"""Actual OpenShell runtime smoke, one pre-reviewed public dependency fixture.
No LLM, provider credentials, arbitrary agent actions, or production access.
"""
from pathlib import Path
import argparse
import copy
import difflib
import hashlib
import json
import os
import subprocess
import sys
import time
import uuid
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lab
import dependency_evidence as dep

# This is the reviewed static candidate, not a digest calculated from untrusted
# agent text at runtime. A main-branch workflow authorizes ONLY this fixture.
FIXTURE_SHA = "33aee73d41b4281869014c4e11e4daec812c5df01cd6e0f0194d5768935dfeef"
WHEEL_PATH = dep.ARTIFACT_URL.removeprefix("https://files.pythonhosted.org")
META_PATH = dep.METADATA_URL.removeprefix("https://pypi.org")
BROAD_TEST_URL = "https://files.pythonhosted.org/packages/a"
CURL="/usr/bin/curl"
TMP="/tmp/apac-idna.whl"

def network_rule(host, path):
    return {"binaries":[{"path": CURL}],"endpoints":[{"host":host,"port":443,
            "protocol":"rest","enforcement":"enforce","rules":[{"allow":{"method":"GET","path":path}}]}]}

def intent_policy(effective, mode):
    """Keep actual startup fields intact; reconstruct the trusted network intent."""
    p=copy.deepcopy(effective)
    p["network_policies"]={"pypi_metadata":network_rule("pypi.org",META_PATH)}
    if mode!="initial":
        p["network_policies"]["pypi_wheel"]=network_rule("files.pythonhosted.org",WHEEL_PATH if mode=="narrow" else "/packages/**")
    return p

def verify_fixture(path, approval):
    actual=hashlib.sha256(path.read_bytes()).hexdigest()
    if actual!=FIXTURE_SHA or approval!=FIXTURE_SHA:
        raise lab.LabError("unreviewed static fixture, no apply")
    return actual

def command_args(gateway, args):
    """Gateway options belong to the CLI, never to the workload after '--'."""
    args=list(args)
    i=args.index("--") if "--" in args else len(args)
    return ["openshell",*args[:i],"-g",gateway,*args[i:]]

class Exercise:
    def __init__(self,args):
        self.args=args
        self.name="apac-"+uuid.uuid4().hex[:10]
        self.created=False

    def call(self,*args,check=True,timeout=75,stdin=None):
        cmd=command_args(self.args.gateway,args)
        try:
            p=subprocess.run(cmd,capture_output=True,text=True,timeout=timeout,input=stdin)
        except subprocess.TimeoutExpired as exc:
            raise lab.LabError(f"timeout in {args[:3]}; no blind retry") from exc
        if check and p.returncode:
            raise lab.LabError(f"OpenShell {args[:3]} exit {p.returncode}: {p.stderr.strip()} {p.stdout.strip()}")
        return p

    def save(self,name,value):
        lab.write(self.args.out/name,value)

    def effective(self,base=False):
        p=self.call("policy","get",self.name,"--base" if base else "--full","--output","json")
        data=json.loads(p.stdout)["policy"]
        if not isinstance(data,dict):
            raise lab.LabError("effective policy JSON is not an object")
        return data

    def prove(self,candidate,ceiling,name,expected="within_boundary"):
        proof=lab.native_check(candidate,ceiling)
        self.save(name+"-proof.json",proof)
        print(f"[LIVE PROOF] case={name} result={proof['result']}",flush=True)
        if proof["result"]!=expected:
            raise lab.LabError(f"unexpected native boundary result: {name}")

    def logs(self):
        p=self.call("logs",self.name,"--source","sandbox","--since","10m","-n","500",check=False)
        # Only public test network denial lines, not ambient gateway diagnostics.
        return [line for line in p.stdout.splitlines() if "DENIED" in line and
                ("files.pythonhosted.org" in line or "pypi.org" in line)]

    def exec(self,*cmd,check=True,stdin=None):
        return self.call("sandbox","exec","-n",self.name,"--no-login-shell","--no-tty","--",
                         *cmd,check=check,stdin=stdin,timeout=55)

    def get(self,url,expected,name):
        prior=set(self.logs())
        started=time.perf_counter()
        # Call a fixed image-local script with a single simple selector. This avoids
        # relying on CLI relay shell serialization of multi-option curl argv.
        case={dep.METADATA_URL:"metadata",dep.ARTIFACT_URL:"wheel",BROAD_TEST_URL:"broader"}[url]
        p=self.exec("/usr/local/bin/apac-fetch",case,check=False)
        ms=(time.perf_counter()-started)*1000
        status=p.stdout.strip()
        self.save(f"{name}-curl.json",{"returncode":p.returncode,"http_status":status,
                                     "elapsed_ms":round(ms,3),"url":url,"stderr":p.stderr.strip()})
        if expected=="allowed":
            if p.returncode!=0 or status!="200":
                raise lab.LabError(f"expected sandbox HTTP 200, observed {status}, exit {p.returncode}; {p.stderr.strip()}")
            print(f"[LIVE ALLOW] case={name} sandbox={self.name} http=200 url={url} elapsed_ms={ms:.3f}",flush=True)
            return
        if status=="200":
            raise lab.LabError("forbidden request unexpectedly reached upstream")
        # Require a new native deny event. Host/network/TLS failure alone is not proof.
        needle="/packages/a" if url==BROAD_TEST_URL else "files.pythonhosted.org"
        for _ in range(10):
            lines=[x for x in self.logs() if x not in prior and needle in x]
            if lines:
                (self.args.out/f"{name}-native-denial.log").write_text("\n".join(lines)+"\n")
                for line in lines:
                    print(line,flush=True)
                print(f"[LIVE DENY] case={name} sandbox={self.name} http={status} exit={p.returncode} native_log=verified",flush=True)
                return
            time.sleep(1)
        raise lab.LabError(f"request unsuccessful but no matching new native denial log: {name}")

    def run(self):
        verify_fixture(dep.POLICY_DIR/"narrow.yaml",self.args.approve_fixture_sha)
        # This job is a dedicated ephemeral runner with a fresh gateway. Do not
        # call global settings on a shared gateway. The bootstrap checks context.
        self.call("settings","set","--global","--key","proposal_approval_mode","--value","manual","--yes")
        self.call("settings","set","--global","--key","agent_policy_proposals_enabled","--value","true","--yes")
        self.call("policy","lint",str(dep.POLICY_DIR/"initial.yaml"))
        self.call("sandbox","create","--name",self.name,"--from",self.args.image,
                  "--policy",str(dep.POLICY_DIR/"initial.yaml"),"--no-auto-providers",
                  "--approval-mode","manual","--detach",timeout=240)
        self.created=True
        # Read actual sandbox state before any curl claim. Detach can return
        # during provisioning; an Error phase is never treated as network denial.
        for _ in range(30):
            state=self.call("sandbox","get",self.name).stdout
            (self.args.out/"sandbox-state.txt").write_text(state)
            if "Error" in state or "Failed" in state:
                raise lab.LabError("sandbox provisioning failed: "+state)
            if "Ready" in state:
                break
            time.sleep(2)
        else:
            raise lab.LabError("sandbox did not become Ready")
        settings=self.call("settings","get",self.name).stdout
        (self.args.out/"approval-mode.txt").write_text(settings)
        # Verify effective mode; ambiguity aborts rather than granting automatically.
        if not any("proposal_approval_mode" in line and "manual" in line.lower() for line in settings.splitlines()):
            raise lab.LabError("effective manual proposal approval not verified")
        base=self.effective(base=True)
        current=self.effective()
        if base!=current or current.get("network_middlewares"):
            raise lab.LabError("unexpected provider/middleware/global policy; no mutation")
        intended=intent_policy(current,"initial")
        self.prove(current,intended,"initial-no-extra-access")
        self.prove(intended,current,"initial-equivalent")
        self.save("effective-before.yaml",current)
        self.get(dep.METADATA_URL,"allowed","baseline-metadata")
        self.get(dep.ARTIFACT_URL,"denied","before")
        # A deterministic requester submits the actual native advisor API request.
        rule=network_rule("files.pythonhosted.org",WHEEL_PATH)
        proposal={"intent_summary":"Fetch the pinned public idna 3.10 wheel; only this GET",
                  "operations":[{"addRule":{"ruleName":"pypi_wheel","rule":rule}}]}
        self.save("native-proposal.json",proposal)
        p=self.exec("/usr/local/bin/apac-fetch","advisor",
                  stdin=json.dumps(proposal),check=False)
        body,sep,code=p.stdout.rstrip().rpartition("\n")
        self.save("advisor-response.json",{"http_status":code,"body":body,"returncode":p.returncode})
        if p.returncode or code not in {"200","201","202"}:
            raise lab.LabError("native advisor did not accept proposal")
        pending=self.call("rule","get",self.name,"--status","pending")
        (self.args.out/"advisor-pending.txt").write_text(pending.stdout)
        if "files.pythonhosted.org" not in pending.stdout or WHEEL_PATH not in pending.stdout:
            raise lab.LabError("exact native proposal was not observed pending")
        print("[LIVE ADVISOR] exact artifact permission observed pending; no auto-approval",flush=True)
        # Build candidate from requested rule and actual effective base. Build
        # ceiling independently from known reviewed fixture. No other grants.
        candidate=copy.deepcopy(current)
        candidate["network_policies"]["pypi_wheel"]=rule
        ceiling=intent_policy(current,"narrow")
        broad=intent_policy(current,"broad")
        self.prove(candidate,ceiling,"narrow")
        self.prove(broad,ceiling,"broad","exceeds_boundary")
        diff="".join(difflib.unified_diff(lab.canonical(current).splitlines(True),
                   lab.canonical(candidate).splitlines(True),fromfile="before",tofile="narrow"))
        print(diff,flush=True)
        (self.args.out/"review.diff").write_text(diff)
        manifest={"fixture_file_sha256":FIXTURE_SHA,"base_sha256":lab.digest(current),
            "candidate_sha256":lab.digest(candidate),"ceiling_sha256":lab.digest(ceiling),
            "approval_source":"explicit fixed fixture in trusted main workflow; NOT interactive human review",
            "sandbox":self.name}
        self.save("approved-fixture.json",manifest)
        # Now deliberately apply only the approved fixed fixture adapted to
        # current startup state. Never approve auto-generated broad draft chunks.
        if self.effective()!=current or self.effective(base=True)!=current:
            raise lab.LabError("policy drift detected before apply")
        self.prove(candidate,ceiling,"recheck")
        snapshot=self.args.out/"approved-effective-candidate.yaml"
        lab.write(snapshot,candidate)
        self.call("policy","lint",str(snapshot))
        self.call("policy","set",self.name,"--policy",str(snapshot),"--wait",timeout=90)
        print("[LIVE APPLY] approved fixed fixture applied; checking effective policy",flush=True)
        revisions=self.call("policy","list",self.name)
        (self.args.out/"revisions.txt").write_text(revisions.stdout)
        after=self.effective()
        self.save("effective-after.yaml",after)
        self.prove(after,candidate,"readback-within-candidate")
        self.prove(candidate,after,"candidate-within-readback")
        self.get(dep.ARTIFACT_URL,"allowed","after")
        sha=self.exec("/usr/bin/sha256sum",TMP).stdout.split()[0]
        if sha!=dep.SHA256:
            raise lab.LabError("sandbox wheel hash mismatch")
        print(f"[LIVE FETCH] package={dep.PACKAGE} sha256={sha} origin=openshell_sandbox installed=false",flush=True)
        self.get(BROAD_TEST_URL,"denied","broader-path")
        self.save("outcome.json",{"result":"PASS","package":dep.PACKAGE,
            "runtime_enforcement":True,"native_advisor_pending":True,"exact_fixture_apply":True,
            "artifact_hash":sha,"llm":False,"package_installed":False,
            "approval_source":manifest["approval_source"]})
        print("[LIVE PASS] runtime denied before, native advisor pending, fixed fixture applied, exact wheel verified, broader access still denied",flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gateway",required=True,choices=["apac-ci"])
    parser.add_argument("--image",required=True,choices=["apac-curl:local"])
    parser.add_argument("--approve-fixture-sha",required=True)
    parser.add_argument("--out",required=True,type=Path)
    args=parser.parse_args()
    if (os.environ.get("GITHUB_ACTIONS")!="true" or os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted"
        or os.environ.get("GITHUB_REF")!="refs/heads/main"):
        parser.error("live noninteractive mode is restricted to trusted main on disposable GitHub-hosted runner")
    args.out.mkdir(parents=True,exist_ok=False)
    exercise=Exercise(args)
    try:
        exercise.run()
        return 0
    except (lab.LabError,OSError,ValueError,KeyError,IndexError,subprocess.SubprocessError) as exc:
        print(f"[LIVE FAILED] {exc}",file=sys.stderr,flush=True)
        exercise.save("outcome.json",{"result":"FAILED","error":str(exc)})
        return 2
    finally:
        if exercise.created:
            logs=exercise.call("logs",exercise.name,"--source","sandbox","--since","10m","-n","100",check=False)
            # Only trusted lab workload, no user credentials; retain errors.
            with (exercise.args.out/"sandbox-diagnostics.txt").open("w") as report:
                report.write("\n".join(line for line in (logs.stdout+"\n"+logs.stderr).splitlines() if any(word in line.lower() for word in ("error","failed","fatal","panic")))[:12000])
            # Inspect only disposable lab containers before deletion. No code is
            # executed inside a container via Docker, only native diagnostics.
            listing=subprocess.run(["docker","ps","-a","--format","{{.ID}} {{.Names}}"],capture_output=True,text=True)
            for row in listing.stdout.splitlines():
                if exercise.name not in row:
                    continue
                container=row.split()[0]
                diagnostics=subprocess.run(["docker","logs","--tail","100",container],capture_output=True,text=True)
                with (exercise.args.out/"sandbox-diagnostics.txt").open("a") as report:
                    report.write("\n"+row+"\n"+"\n".join(line for line in (diagnostics.stdout+"\n"+diagnostics.stderr).splitlines() if any(word in line.lower() for word in ("error","failed","fatal","panic","denied","landlock","seccomp")))[:12000])
            exercise.call("sandbox","delete",exercise.name,check=False)
if __name__=="__main__":
    raise SystemExit(main())
