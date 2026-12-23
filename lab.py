"""Agent Permissions as Code: deterministic, restricted lab (not a security boundary)."""
from __future__ import annotations
import argparse
import copy
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
POLICIES = ROOT / "policies"
VERSION = "0.1.14"
HOST = "host.openshell.internal"
PORT = 18080
BINARY = "/usr/bin/curl"
RULE = "mock_ops"
DOMAINS = {"filesystem", "network_l4", "network_rest", "process", "landlock"}

class LabError(Exception):
    pass

def canonical(data):
    # JSON is a YAML 1.2 subset and OpenShell accepts JSON policy files.
    return json.dumps(data, sort_keys=True, indent=2, ensure_ascii=True) + "\n"

def digest(data):
    return hashlib.sha256(canonical(data).encode()).hexdigest()

def load(path):
    def unique(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise LabError(f"duplicate key: {k}")
            obj[k] = v
        return obj
    try:
        return json.loads(Path(path).read_text(), object_pairs_hook=unique)
    except (OSError, ValueError) as exc:
        raise LabError(f"cannot read {path}: {exc}") from exc

def write(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # atomic replace, so the simulated state never contains a partial file
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".write-")
    try:
        with os.fdopen(fd, "w") as out:
            out.write(canonical(obj))
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)

def baseline():
    return load(POLICIES / "initial.yaml")

def ceiling():
    return load(POLICIES / "ceiling.yaml")

def endpoint(policy):
    return policy["network_policies"][RULE]["endpoints"][0]

def permissions(policy):
    """Strict subset: same exact startup fields, one endpoint/binary, explicit REST rules.
    Refuse every other shape; a simulation must not silently model new features.
    """
    try:
        copy_policy = copy.deepcopy(policy)
        rules = endpoint(copy_policy).pop("rules")
        reference = baseline()
        endpoint(reference).pop("rules")
        if copy_policy != reference:
            raise LabError("unsupported policy shape: only mock endpoint's REST allow list may change")
        if not isinstance(rules, list):
            raise LabError("rules must be a list")
        pairs = set()
        for rule in rules:
            if set(rule) != {"allow"} or set(rule["allow"]) != {"method", "path"}:
                raise LabError("unsupported rule")
            method, path = rule["allow"]["method"], rule["allow"]["path"]
            if method not in {"GET", "POST", "DELETE"} or path not in {"/health", "/metrics", "/deploy"}:
                raise LabError("unsupported method/path; use lab fixtures only")
            if (method, path) in pairs:
                raise LabError("duplicate rule")
            pairs.add((method, path))
        return pairs
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise LabError("malformed policy") from exc

def proposal_candidate(base, request):
    permissions(base)
    if set(request) != {"name", "reason", "method", "path"}:
        raise LabError("unexpected proposal fields")
    if not isinstance(request["name"], str) or not isinstance(request["reason"], str) or not request["reason"].strip():
        raise LabError("proposal must give a name and reason")
    candidate = copy.deepcopy(base)
    endpoint(candidate)["rules"].append({"allow": {"method": request["method"], "path": request["path"]}})
    permissions(candidate)
    return candidate

def check_local(candidate, bound):
    delta = sorted(permissions(candidate) - permissions(bound))
    return {"engine": "simulation", "result": "exceeds_boundary" if delta else "within_lab_subset",
            "counterexamples": [f"{m} {p}" for m, p in delta],
            "note": "Educational exact-match subset, NOT the OpenShell policy prover."}

def verify_native_result(code, stdout):
    try:
        result = json.loads(stdout)
        if (result.get("schema_version") != 1 or result.get("prover_version") != VERSION or
                result.get("check") != "boundary" or result.get("exit_code") != code):
            raise LabError("unexpected native proof identity/schema/exit code")
        domains = result["coverage"]["domains"]
        if not isinstance(domains, list) or not all(isinstance(x, str) for x in domains):
            raise ValueError("coverage.domains must be a list of strings")
        if code == 0 and result["result"] == "within_boundary" and DOMAINS <= set(domains):
            return result
        if code == 1 and result["result"] == "exceeds_boundary" and DOMAINS <= set(domains):
            return result
        raise LabError(f"native proof did not establish a decision: exit={code}, result={result.get('result')}, reason={result.get('reason_code')}, coverage={domains}")
    except (ValueError, KeyError, TypeError) as exc:
        raise LabError(f"invalid native prover JSON: {exc}") from exc

def native_check(candidate, boundary, executable=None):
    binary = executable or os.environ.get("OPENSHELL_PROVER", "openshell-prover")
    if not shutil.which(binary):
        raise LabError("native openshell-prover missing; install pinned v0.1.14; no fallback")
    with tempfile.TemporaryDirectory() as d:
        cand, bound = Path(d) / "candidate.yaml", Path(d) / "boundary.yaml"
        write(cand, candidate)
        write(bound, boundary)
        try:
            version = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=5)
            if version.returncode or VERSION not in version.stdout.split():
                raise LabError(f"expected native prover {VERSION}, saw: {version.stdout.strip()}")
            proc = subprocess.run([binary, "check", str(cand), "--boundary", str(bound), "--output", "json"],
                                  capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise LabError(f"native prover could not complete: {exc}") from exc
        report = verify_native_result(proc.returncode, proc.stdout)
        return {"engine": "openshell-prover", "version": VERSION, **report}

def expected_manifest(base, candidate, request, bound):
    return {"base_sha256": digest(base), "candidate_sha256": digest(candidate),
            "proposal_sha256": digest(request), "boundary_sha256": digest(bound)}

def make_bundle(directory, request, base=None, bound=None):
    base = baseline() if base is None else base
    bound = ceiling() if bound is None else bound
    directory = Path(directory)
    if directory.exists():
        raise LabError(f"bundle already exists: {directory}; use another directory")
    candidate = proposal_candidate(base, request)
    directory.mkdir(parents=True)
    for name, data in [("base.yaml", base), ("candidate.yaml", candidate), ("proposal.json", request),
                       ("manifest.json", expected_manifest(base, candidate, request, bound))]:
        write(directory / name, data)
    diff = difflib.unified_diff(canonical(base).splitlines(True), canonical(candidate).splitlines(True),
                               fromfile="policy/base.yaml", tofile="policy/candidate.yaml")
    (directory / "review.diff").write_text("".join(diff))
    return load(directory / "manifest.json")

def validate_bundle(directory, base=None, bound=None):
    base = baseline() if base is None else base
    bound = ceiling() if bound is None else bound
    directory = Path(directory)
    request = load(directory / "proposal.json")
    candidate = load(directory / "candidate.yaml")
    if load(directory / "base.yaml") != base or candidate != proposal_candidate(base, request):
        raise LabError("bundle candidate or base no longer matches proposal/trusted base")
    manifest = expected_manifest(base, candidate, request, bound)
    if load(directory / "manifest.json") != manifest:
        raise LabError("bundle manifest mismatch")
    return candidate, manifest

def check_bundle(directory, engine, base=None, bound=None):
    bound = ceiling() if bound is None else bound
    candidate, manifest = validate_bundle(directory, base, bound)
    local = check_local(candidate, bound)
    # Do not bypass native check for broad cases: show the real prover's counterexample.
    report = local if engine == "simulation" else native_check(candidate, bound)
    # Native proof must also agree with our restricted lab invariant.
    if engine == "native":
        if (report["result"] == "within_boundary") != (local["result"] == "within_lab_subset"):
            raise LabError("native check disagrees with lab invariant")
    return {**report, "manifest": manifest}

def passed(report):
    return report["result"] in {"within_lab_subset", "within_boundary"}

def approve(directory, engine, token):
    report = check_bundle(directory, engine)
    if not passed(report):
        raise LabError("candidate exceeds the ceiling")
    manifest = report["manifest"]
    if token != manifest["candidate_sha256"]:
        raise LabError("approval must identify the full candidate digest")
    approval = {"manifest": manifest, "engine": engine,
                "statement": "Operator reviewed this exact candidate in this educational lab."}
    write(Path(directory) / "approval.json", approval)
    return approval

def apply_simulated(directory, state, engine):
    state = Path(state)
    if not state.exists():
        raise LabError("run init before apply")
    current = load(state)
    if current != baseline():
        raise LabError("live simulated state drifted or change already applied; rebuild proposal")
    report = check_bundle(directory, engine, current)
    if not passed(report):
        raise LabError("candidate blocked")
    approved = load(Path(directory) / "approval.json")
    if approved != {"manifest": report["manifest"], "engine": engine,
                    "statement": "Operator reviewed this exact candidate in this educational lab."}:
        raise LabError("missing/mismatched approval for candidate, boundary, base or engine")
    candidate, _ = validate_bundle(directory, current)
    write(state, candidate)
    return {"result": "applied_to_simulated_state_only", "candidate_sha256": digest(candidate)}

def decision(policy, method, path):
    return "allowed" if (method, path) in permissions(policy) else "denied"

def run_cli(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init", help="initialize local simulated state")
    p.add_argument("state", type=Path)
    p = sub.add_parser("propose", help="write reviewable candidate/diff, no runtime changes")
    p.add_argument("request", type=Path)
    p.add_argument("bundle", type=Path)
    for name in ("check", "approve", "apply"):
        p = sub.add_parser(name)
        p.add_argument("bundle", type=Path)
        p.add_argument("--engine", choices=["simulation", "native"], default="simulation")
        if name == "approve":
            p.add_argument("--digest", help="exact digest; if absent, prompted interactively")
        if name == "apply":
            p.add_argument("--state", type=Path, required=True)
    p = sub.add_parser("probe", help="simulate exact-match authorization only")
    p.add_argument("state", type=Path)
    p.add_argument("method")
    p.add_argument("path")
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            if args.state.exists():
                raise LabError("refusing to overwrite state")
            write(args.state, baseline())
            result = {"result": "initialized_simulated_state"}
        elif args.command == "propose":
            result = make_bundle(args.bundle, load(args.request))
        elif args.command == "check":
            result = check_bundle(args.bundle, args.engine)
            print(canonical(result), end="")
            return 0 if passed(result) else 1
        elif args.command == "approve":
            token = args.digest if args.digest is not None else input("Type reviewed candidate SHA-256: ").strip()
            result = approve(args.bundle, args.engine, token)
        elif args.command == "apply":
            result = apply_simulated(args.bundle, args.state, args.engine)
        else:
            result = {"engine": "simulation", "method": args.method, "path": args.path,
                      "result": decision(load(args.state), args.method, args.path)}
        print(canonical(result), end="")
        return 0
    except (LabError, OSError, EOFError) as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(run_cli())
