"""Host reviewer: fixed fixture only, on the disposable demo runner."""
import copy
import difflib
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import lab
import dependency_evidence as dep
from live_dependency import Exercise, command_args, intent_policy, network_rule, verify_fixture, FIXTURE_SHA, WHEEL_PATH

def main():
    if (os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
        or os.environ.get("GITHUB_REF") not in {"refs/heads/main", "refs/heads/demo/agent-permissions"}):
        raise RuntimeError("disposable hosted main or demo branch only")
    out = ROOT / ".lab/local-agent"
    out.mkdir(parents=True, exist_ok=False)
    ex = Exercise(SimpleNamespace(gateway="apac-ci", image="apac-local-agent", out=out))
    worker = None
    printed = False
    try:
        verify_fixture(dep.POLICY_DIR / "narrow.yaml", FIXTURE_SHA)
        ex.call("settings","set","--global","--key","proposal_approval_mode","--value","manual","--yes")
        ex.call("settings","set","--global","--key","agent_policy_proposals_enabled","--value","true","--yes")
        ex.call("sandbox","create","--name",ex.name,"--from","apac-local-agent",
                "--policy",str(dep.POLICY_DIR/"initial.yaml"),"--no-auto-providers",
                "--approval-mode","manual","--detach",timeout=240)
        ex.created = True
        for _ in range(30):
            state = ex.call("sandbox","get",ex.name).stdout
            if "Phase: Ready" in state:
                break
            if "Phase: Error" in state:
                raise RuntimeError(state)
            time.sleep(2)
        else:
            raise RuntimeError("sandbox not ready")
        mode = ex.call("settings","get",ex.name).stdout
        if not any("proposal_approval_mode" in line and "manual" in line.lower() for line in mode.splitlines()):
            raise RuntimeError("manual approval not verified")
        before = ex.effective()
        if before != ex.effective(True) or before.get("network_middlewares"):
            raise RuntimeError("unexpected policy overlay")
        intended = intent_policy(before,"initial")
        ex.prove(before,intended,"base-within-intent")
        ex.prove(intended,before,"intent-within-base")
        log = out / "agent.log"
        with log.open("w") as stream:
            worker = subprocess.Popen(command_args("apac-ci",["sandbox","exec","-n",ex.name,
                "--no-login-shell","--no-tty","--","/usr/bin/python3","/usr/local/bin/apac-agent.py"]),
                stdout=stream, stderr=subprocess.STDOUT)
            for _ in range(90):
                if "REQUESTED " in log.read_text():
                    break
                if worker.poll() is not None:
                    raise RuntimeError("agent stopped before proposal: "+log.read_text()[-2000:])
                time.sleep(2)
            else:
                raise RuntimeError("agent proposal timed out")
            denied = [line for line in ex.logs() if "files.pythonhosted.org" in line]
            if not denied:
                raise RuntimeError("native denial not observed")
            print("\n".join(denied), flush=True)
            (out/"initial-denial.log").write_text("\n".join(denied)+"\n")
            pending = ex.call("rule","get",ex.name,"--status","pending").stdout
            (out/"pending.txt").write_text(pending)
            if WHEEL_PATH not in pending:
                raise RuntimeError("exact wheel proposal missing")
            candidate = copy.deepcopy(before)
            candidate["network_policies"]["pypi_wheel"] = network_rule("files.pythonhosted.org",WHEEL_PATH)
            ceiling = intent_policy(before,"narrow")
            ex.prove(candidate,ceiling,"exact-request")
            ex.prove(intent_policy(before,"broad"),ceiling,"broad-request","exceeds_boundary")
            diff="".join(difflib.unified_diff(lab.canonical(before).splitlines(True),
                lab.canonical(candidate).splitlines(True),fromfile="initial",tofile="reviewed"))
            (out/"review.diff").write_text(diff)
            print(diff,flush=True)
            if ex.effective()!=before or ex.effective(True)!=before:
                raise RuntimeError("policy drift")
            snapshot=out/"approved-candidate.yaml"
            lab.write(snapshot,candidate)
            ex.call("policy","lint",str(snapshot))
            ex.call("policy","set",ex.name,"--policy",str(snapshot),"--wait",timeout=90)
            after=ex.effective()
            ex.prove(after,candidate,"readback")
            ex.prove(candidate,after,"reverse-readback")
            print("REVIEW APPROVED fixed CI fixture; same sandbox resumes",flush=True)
            if worker.wait(timeout=180)!=0:
                raise RuntimeError("agent did not finish")
        report=log.read_text()
        print(report,flush=True)
        printed = True
        if "AGENT FINISHED verified wheel "+dep.SHA256 not in report:
            raise RuntimeError("verified wheel hash missing")
        for _ in range(15):
            lines = [line for line in ex.logs() if "/packages/a" in line]
            if lines:
                print("\n".join(lines), flush=True)
                (out/"broader-denial.log").write_text("\n".join(lines)+"\n")
                break
            time.sleep(1)
        else:
            raise RuntimeError("native broader-path denial missing")
        print("PASS: local LLM chose tools, OpenShell denied, scoped permission applied, same agent finished")
    finally:
        if worker is not None and worker.poll() is None:
            worker.terminate()
        if not printed and (out/"agent.log").exists():
            print((out/"agent.log").read_text()[-10000:], flush=True)
        if ex.created:
            ex.call("sandbox","delete",ex.name,check=False)

if __name__ == "__main__":
    main()
