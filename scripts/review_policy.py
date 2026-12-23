"""Review a candidate document as data using trusted code and ceiling."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lab

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("candidate",type=Path)
    args=p.parse_args()
    try:
        candidate=lab.load(args.candidate)
        bound=lab.ceiling()
        local=lab.check_local(candidate,bound)
        native=lab.native_check(candidate,bound)
        report={"candidate_sha256":lab.digest(candidate),"boundary_sha256":lab.digest(bound),
                "simulation":local,"native":native}
        print(lab.canonical(report),end="")
        return 0 if lab.passed(local) and lab.passed(native) else 1
    except lab.LabError as exc:
        print(f"BLOCKED: {exc}",file=sys.stderr)
        return 2
if __name__=="__main__":
    raise SystemExit(main())
