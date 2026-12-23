"""Run the local review and approval exercise."""
import argparse
from pathlib import Path
import json
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
def call(*args, expect=0):
    result = subprocess.run([sys.executable, str(root/"lab.py"), *map(str,args)], text=True, capture_output=True)
    if result.returncode != expect:
        raise RuntimeError(f"expected exit {expect}, got {result.returncode}: {result.stderr} {result.stdout}")
    if expect == 2:
        print(result.stderr.strip())
        return None
    return json.loads(result.stdout)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=["simulation", "native"], default="simulation")
    parser.add_argument("--out", type=Path, help="output directory (must be new)")
    parser.add_argument("--test-only", action="store_true", help="supply the test approval")
    args = parser.parse_args()
    temp = None
    if args.out:
        args.out.mkdir(parents=True)
        out = args.out
    else:
        temp = tempfile.TemporaryDirectory()
        out = Path(temp.name)
    state = out / "active.yaml"
    narrow, broad = out / "narrow", out / "broad"
    call("init", state)
    print("BEFORE:", call("probe",state,"GET","/metrics")["result"])
    for name in ("narrow","broad"):
        call("propose",root/"proposals"/(name+".json"),out/name)
    ok = call("check",narrow,"--engine",args.engine)
    bad = call("check",broad,"--engine",args.engine,expect=1)
    (out/"narrow-proof.json").write_text(json.dumps(ok,indent=2)+"\n")
    (out/"broad-proof.json").write_text(json.dumps(bad,indent=2)+"\n")
    print("NARROW:",ok["result"])
    witness = bad.get("counterexample")
    print("BROAD:", bad["result"])
    if witness:
        print("Counterexample:", witness["method"], witness["path"])
    print("REVIEW DIFF:\n"+(narrow/"review.diff").read_text())
    call("apply",narrow,"--state",state,"--engine",args.engine,expect=2)
    print("Candidate digest:",ok["manifest"]["candidate_sha256"])
    token = ok["manifest"]["candidate_sha256"] if args.test_only else input("Approve candidate SHA-256: ").strip()
    call("approve",narrow,"--engine",args.engine,"--digest",token)
    call("apply",narrow,"--state",state,"--engine",args.engine)
    print("AFTER GET /metrics:",call("probe",state,"GET","/metrics")["result"])
    print("AFTER POST /deploy:",call("probe",state,"POST","/deploy")["result"])
    print("PASS: local state updated")
    if temp:
        temp.cleanup()

if __name__=="__main__":
    main()
