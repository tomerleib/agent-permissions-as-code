#!/usr/bin/env python3
"""Reproducible CI gate + optional actual read-only PyPI fetch.
No LLM invocation, live OpenShell gateway, or package installation.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import lab

PACKAGE = "idna==3.10"
FILENAME = "idna-3.10-py3-none-any.whl"
METADATA_URL = "https://pypi.org/pypi/idna/3.10/json"
ARTIFACT_URL = "https://files.pythonhosted.org/packages/76/c6/c88e154df9c4e1a2a66ccf0005a88dfb2650c1dffb6f5ce603dfbd452ce3/"+FILENAME
SHA256 = "946d195a0d259cbba61165e88e65941f16e9b36ea6ddb97f00452bae8b1287d3"
POLICY_DIR = lab.POLICIES/"dependency"
CURL="/usr/bin/curl"

def validate_metadata(payload):
    if payload["info"]["name"].lower() != "idna" or payload["info"]["version"] != "3.10":
        raise lab.LabError("registry metadata name/version mismatch")
    matches=[a for a in payload["urls"] if a["filename"]==FILENAME]
    if len(matches)!=1:
        raise lab.LabError("pinned wheel absent or ambiguous")
    match=matches[0]
    if match["url"] != ARTIFACT_URL or match["digests"]["sha256"] != SHA256:
        raise lab.LabError("registry metadata does not match pinned URL/hash")
    return match

def fetch(url):
    # Only exact hard-coded endpoints. Read bytes without installing/importing the wheel.
    if url not in {METADATA_URL,ARTIFACT_URL}:
        raise lab.LabError("refusing unrecognized URL")
    with tempfile.TemporaryDirectory() as d:
        dest=Path(d)/"download"
        started=time.perf_counter_ns()
        p=subprocess.run([CURL,"-q","--proto","=https","--max-redirs","0","--max-time","45",
                          "--max-filesize","2097152","--fail","--silent","--show-error",
                          "--output",str(dest),"--write-out","%{http_code}",url],
                         capture_output=True,text=True,timeout=50)
        elapsed=(time.perf_counter_ns()-started)/1e6
        if p.returncode or p.stdout != "200":
            raise lab.LabError(f"fetch failed: HTTP {p.stdout}; curl {p.returncode}; {p.stderr.strip()}")
        return dest.read_bytes(),round(elapsed,3)

def proof(candidate, ceiling, binary):
    started=time.perf_counter_ns()
    p=subprocess.run([binary,"check",str(candidate),"--boundary",str(ceiling),"--output","json"],
                     text=True,capture_output=True,timeout=30,cwd=lab.ROOT)
    elapsed=(time.perf_counter_ns()-started)/1e6
    result=lab.verify_native_result(p.returncode,p.stdout)
    return result,round(elapsed,3),p.stdout

def validate_artifact(data, expected_size):
    if len(data)!=expected_size or hashlib.sha256(data).hexdigest()!=SHA256:
        raise lab.LabError("wheel size or SHA-256 mismatch")
    return hashlib.sha256(data).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--fetch",action="store_true",help="actually fetch exact public PyPI metadata and pinned wheel, never execute/install")
    args=parser.parse_args()
    args.out.mkdir(parents=True)
    logs=[]
    def log(line):
        logs.append(line)
        print(line,flush=True)
    try:
        binary=shutil.which(os.environ.get("OPENSHELL_PROVER","openshell-prover"))
        if not binary:
            raise lab.LabError("native prover missing; no simulation fallback")
        version=subprocess.run([binary,"--version"],capture_output=True,text=True,timeout=5,check=True).stdout.strip()
        if version != "openshell-prover "+lab.VERSION:
            raise lab.LabError("wrong native prover version")
        log(f"[ENV] host={platform.system()}-{platform.machine()} python={platform.python_version()} prover={lab.VERSION} execution_context={'github-actions-env' if os.environ.get('GITHUB_ACTIONS')=='true' else 'local-ci-entrypoint'} sandbox=not_run llm=not_run")
        log(f"[REQUEST] package={PACKAGE} registry=pypi.org artifact_host=files.pythonhosted.org requester=deterministic_harness")
        log(f"[REQUEST] method=GET url={ARTIFACT_URL}")
        comparisons=[("before","narrow","initial","exceeds_boundary"),
                     ("narrow","narrow","ceiling","within_boundary"),
                     ("broad","broad","ceiling","exceeds_boundary")]
        outcomes={}
        for name,candidate_name,ceiling_name,expected in comparisons:
            candidate=POLICY_DIR/(candidate_name+".yaml")
            ceiling=POLICY_DIR/(ceiling_name+".yaml")
            result,ms,raw=proof(candidate.relative_to(lab.ROOT),ceiling.relative_to(lab.ROOT),binary)
            (args.out/(name+"-native.json")).write_text(raw)
            lines=len(candidate.read_text().splitlines())
            log(f"[PROOF] case={name} result={result['result']} expected={expected} exit={result['exit_code']} yaml_lines={lines} elapsed_ms={ms:.3f}")
            if result["result"]!=expected:
                raise lab.LabError(f"unexpected native verdict: {name}")
            outcomes[name]={"result":result["result"],"elapsed_ms":ms,"yaml_lines":lines}
            if result["counterexample"] is not None:
                cx=result["counterexample"]
                log(f"[COUNTEREXAMPLE] case={name} method={cx['method']} host={cx['host']} path={cx['path']}")
                outcomes[name]["counterexample"]=cx
        log("[GATE] baseline=insufficient narrow=inside_ceiling broad=outside_ceiling runtime_enforcement=not_tested")
        # This is a deliberate CI fixture for a known public read, not a runtime policy apply.
        fetch_report=None
        if args.fetch:
            metadata_data,metadata_ms=fetch(METADATA_URL)
            meta=validate_metadata(json.loads(metadata_data))
            data,wheel_ms=fetch(ARTIFACT_URL)
            actual=validate_artifact(data,meta["size"])
            fetch_report={"package":PACKAGE,"metadata_url":METADATA_URL,"artifact_url":ARTIFACT_URL,"sha256":actual,
                          "bytes":len(data),"metadata_elapsed_ms":metadata_ms,"wheel_elapsed_ms":wheel_ms,
                          "installed":False,"executed":False,"network_origin":"host_not_openshell_sandbox"}
            log(f"[FETCH] package={PACKAGE} origin=host_not_openshell_sandbox http=200 bytes={len(data)} sha256={actual} elapsed_ms={wheel_ms:.3f} installed=false")
        else:
            log("[FETCH] skipped (add --fetch to retrieve exact public artifact; not required for native proof)")
        summary={"recorded_utc":datetime.now(timezone.utc).isoformat(),"prover":version,
                 "execution_context":"github-actions-env" if os.environ.get("GITHUB_ACTIONS")=="true" else "local-ci-entrypoint",
                 "sandbox_executed":False,"llm_executed":False,"package":PACKAGE,"proofs":outcomes,"fetch":fetch_report}
        (args.out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
        log("[PASS] native proof and requested fetch checks complete; no runtime denial or hosted CI claim")
        return 0
    except (lab.LabError, OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        log(f"[FAILED] {exc}")
        return 2
    finally:
        (args.out/"ci.log").write_text("\n".join(logs)+"\n")
if __name__=="__main__":
    raise SystemExit(main())
