import copy
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import live_dependency as live
import dependency_evidence as dep
import lab

class LiveDependencyTests(unittest.TestCase):
    def test_gateway_flag_never_leaks_into_workload(self):
        cmd=live.command_args("apac-ci",["sandbox","exec","-n","lab","--","/usr/bin/sha256sum","/tmp/file"])
        self.assertEqual(cmd[cmd.index("--")+1:],["/usr/bin/sha256sum","/tmp/file"])
        self.assertEqual(cmd[cmd.index("-g")+1],"apac-ci")

    def test_reviewed_fixture(self):
        self.assertEqual(live.verify_fixture(dep.POLICY_DIR/"narrow.yaml",live.FIXTURE_SHA),live.FIXTURE_SHA)

    def test_wrong_approval_blocks(self):
        with self.assertRaises(lab.LabError):
            live.verify_fixture(dep.POLICY_DIR/"narrow.yaml","unapproved")

    def test_modified_candidate_blocks(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"changed.yaml"
            p.write_bytes((dep.POLICY_DIR/"narrow.yaml").read_bytes()+b"# changed\n")
            with self.assertRaises(lab.LabError):
                live.verify_fixture(p,live.FIXTURE_SHA)

    def test_exact_narrow_rule_preserves_startup(self):
        effective={"version":1,"process":{"run_as_user":"1000"},"network_policies":{}}
        snapshot=copy.deepcopy(effective)
        p=live.intent_policy(effective,"narrow")
        self.assertEqual(effective,snapshot)
        self.assertEqual(p["process"],effective["process"])
        self.assertEqual(p["network_policies"]["pypi_wheel"]["endpoints"][0]["rules"],
            [{"allow":{"method":"GET","path":live.WHEEL_PATH}}])

if __name__=="__main__":
    unittest.main()
