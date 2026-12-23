"""Translate one lab request to the documented native Advisor API shape; print only."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lab
if len(sys.argv) != 2:
    raise SystemExit("usage: python3 scripts/emit_advisor.py proposals/narrow.json")
request = lab.load(sys.argv[1])
candidate = lab.proposal_candidate(lab.baseline(), request)
ep = lab.endpoint(candidate)
ep["rules"] = ep["rules"][-1:]
payload = {"intent_summary": request["reason"], "operations": [{"addRule": {
    "ruleName": "lab_" + request["name"].replace("-","_"),
    "rule": {"endpoints": [ep], "binaries":[{"path":lab.BINARY}]}
}}]}
print(lab.canonical(payload), end="")
