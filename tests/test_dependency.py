from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import dependency_evidence as dep
import lab

def good_metadata():
    return {"info":{"name":"idna","version":"3.10"},"urls":[{
        "filename":dep.FILENAME,"url":dep.ARTIFACT_URL,"digests":{"sha256":dep.SHA256},"size":70442}]}

class DependencyEvidenceTests(unittest.TestCase):
    def test_metadata_matches_pinned_wheel(self):
        self.assertEqual(dep.validate_metadata(good_metadata())["size"],70442)

    def test_reject_metadata_hash_substitution(self):
        payload=good_metadata()
        payload["urls"][0]["digests"]["sha256"]="0"*64
        with self.assertRaises(lab.LabError):
            dep.validate_metadata(payload)

    def test_reject_metadata_url_substitution(self):
        payload=good_metadata()
        payload["urls"][0]["url"]="https://example.com/other.whl"
        with self.assertRaises(lab.LabError):
            dep.validate_metadata(payload)

    def test_fetch_rejects_unpinned_url_before_network(self):
        with self.assertRaises(lab.LabError):
            dep.fetch("https://example.com/other.whl")

    def test_corrupt_artifact_rejected(self):
        with self.assertRaises(lab.LabError):
            dep.validate_artifact(b"x"*70442,70442)

    @unittest.skipUnless(os.environ.get("OPENSHELL_PROVER"),"requires actual native release")
    def test_dependency_ci_entrypoint_native(self):
        with tempfile.TemporaryDirectory() as d:
            output=Path(d)/"evidence"
            r=subprocess.run([sys.executable,str(lab.ROOT/"scripts/dependency_evidence.py"),"--out",str(output)],
                             capture_output=True,text=True,timeout=30)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            report=json.loads((output/"summary.json").read_text())
            self.assertEqual(report["proofs"]["before"]["result"],"exceeds_boundary")
            self.assertEqual(report["proofs"]["narrow"]["result"],"within_boundary")
            self.assertEqual(report["proofs"]["broad"]["result"],"exceeds_boundary")
            self.assertFalse(report["sandbox_executed"])
            self.assertIsNone(report["fetch"])

if __name__=="__main__":
    unittest.main()
