import copy
from pathlib import Path
import tempfile
import unittest
import threading
import urllib.request
import json
import subprocess
import sys
import os

import lab
from mock_api import make_server

class BundleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.narrow = self.root/"narrow"
        self.broad = self.root/"broad"
        self.request = lab.load(lab.ROOT/"proposals/narrow.json")
        self.manifest = lab.make_bundle(self.narrow,self.request)
        lab.make_bundle(self.broad,lab.load(lab.ROOT/"proposals/broad.json"))
        self.state = self.root/"active.yaml"
        lab.write(self.state,lab.baseline())

    def test_narrow_passes(self):
        self.assertTrue(lab.passed(lab.check_bundle(self.narrow,"simulation")))

    def test_deploy_denied(self):
        result = lab.check_bundle(self.broad,"simulation")
        self.assertFalse(lab.passed(result))
        self.assertEqual(result["counterexamples"],["POST /deploy"])

    def test_narrow_changes_only_requested_permission(self):
        policy,_=lab.validate_bundle(self.narrow)
        self.assertEqual(lab.permissions(policy)-lab.permissions(lab.baseline()),{("GET","/metrics")})

    def test_missing_approval(self):
        with self.assertRaises(lab.LabError):
            lab.apply_simulated(self.narrow,self.state,"simulation")
        self.assertEqual(lab.load(self.state),lab.baseline())

    def test_wrong_digest(self):
        with self.assertRaises(lab.LabError):
            lab.approve(self.narrow,"simulation","0"*64)

    def test_broad_cannot_approve(self):
        with self.assertRaises(lab.LabError):
            lab.approve(self.broad,"simulation",lab.load(self.broad/"manifest.json")["candidate_sha256"])

    def test_apply_rechecks_after_approval(self):
        lab.approve(self.narrow,"simulation",self.manifest["candidate_sha256"])
        lab.write(self.narrow/"candidate.yaml",lab.ceiling()|{"unexpected":True})
        with self.assertRaises(lab.LabError):
            lab.apply_simulated(self.narrow,self.state,"simulation")

    def test_tampered_proposal(self):
        changed = self.request | {"reason":"changed after generating candidate"}
        lab.write(self.narrow/"proposal.json",changed)
        with self.assertRaises(lab.LabError):
            lab.validate_bundle(self.narrow)

    def test_boundary_changed(self):
        # Trusted bound no longer permits this change. Manifest now stale.
        with self.assertRaises(lab.LabError):
            lab.validate_bundle(self.narrow,bound=lab.baseline())

    def test_state_drift(self):
        lab.approve(self.narrow,"simulation",self.manifest["candidate_sha256"])
        lab.write(self.state,lab.ceiling())
        with self.assertRaises(lab.LabError):
            lab.apply_simulated(self.narrow,self.state,"simulation")

    def test_successful_apply_and_replay_rejected(self):
        lab.approve(self.narrow,"simulation",self.manifest["candidate_sha256"])
        lab.apply_simulated(self.narrow,self.state,"simulation")
        self.assertEqual(lab.decision(lab.load(self.state),"GET","/metrics"),"allowed")
        self.assertEqual(lab.decision(lab.load(self.state),"POST","/deploy"),"denied")
        with self.assertRaises(lab.LabError):
            lab.apply_simulated(self.narrow,self.state,"simulation")

    def test_unsupported_protocol(self):
        policy = lab.baseline()
        lab.endpoint(policy)["protocol"]="mcp"
        with self.assertRaises(lab.LabError):
            lab.permissions(policy)

    def test_audit_mode_not_enforce(self):
        policy = lab.baseline()
        lab.endpoint(policy)["enforcement"]="audit"
        with self.assertRaises(lab.LabError):
            lab.permissions(policy)

    def test_unknown_destination(self):
        policy = lab.baseline()
        lab.endpoint(policy)["host"]="example.com"
        with self.assertRaises(lab.LabError):
            lab.permissions(policy)

    def test_wildcard_not_silently_interpreted(self):
        with self.assertRaises(lab.LabError):
            lab.proposal_candidate(lab.baseline(),self.request|{"path":"/**"})

    def test_duplicate_json_key(self):
        p = self.root/"duplicate.json"
        p.write_text('{"version":1,"version":2}')
        with self.assertRaises(lab.LabError):
            lab.load(p)

class NativeAdapterTests(unittest.TestCase):
    def proof(self,code=0,result="within_boundary",domains=lab.DOMAINS):
        return json.dumps({"schema_version":1,"prover_version":lab.VERSION,"check":"boundary",
            "exit_code":code,"result":result,"coverage":{"domains":list(domains)}})

    def test_accept_only_complete_pass(self):
        self.assertEqual(lab.verify_native_result(0,self.proof())["result"],"within_boundary")

    def test_accept_explicit_negative(self):
        self.assertEqual(lab.verify_native_result(1,self.proof(1,"exceeds_boundary"))["result"],"exceeds_boundary")

    def test_reject_unsupported(self):
        with self.assertRaises(lab.LabError):
            lab.verify_native_result(3,self.proof(3,"unsupported"))

    def test_reject_inconclusive(self):
        with self.assertRaises(lab.LabError):
            lab.verify_native_result(3,self.proof(3,"inconclusive"))

    def test_reject_missing_coverage(self):
        with self.assertRaises(lab.LabError):
            lab.verify_native_result(0,self.proof(domains={"filesystem"}))

    def test_reject_wrong_exit(self):
        with self.assertRaises(lab.LabError):
            lab.verify_native_result(1,self.proof())

    def test_reject_malformed_output(self):
        with self.assertRaises(lab.LabError):
            lab.verify_native_result(0,"result: within_boundary")

    def test_missing_prover_fails_closed(self):
        with self.assertRaises(lab.LabError):
            lab.native_check(lab.baseline(),lab.ceiling(),"/definitely-not-installed/openshell-prover")

    @unittest.skipUnless(os.environ.get("OPENSHELL_PROVER"),"set OPENSHELL_PROVER for actual integration")
    def test_real_native_proof_positive_negative(self):
        self.assertEqual(lab.native_check(lab.ceiling(),lab.ceiling())["result"],"within_boundary")
        result=lab.native_check(lab.proposal_candidate(lab.baseline(),lab.load(lab.ROOT/"proposals/broad.json")),lab.ceiling())
        self.assertEqual(result["result"],"exceeds_boundary")
        self.assertEqual(result["counterexample"]["method"],"POST")
        self.assertEqual(result["counterexample"]["path"],"/deploy")

    @unittest.skipUnless(os.environ.get("OPENSHELL_PROVER"),"set OPENSHELL_PROVER for actual integration")
    def test_real_native_refuses_unmodeled_protocol(self):
        p=copy.deepcopy(lab.baseline())
        lab.endpoint(p)["protocol"]="mcp"
        lab.endpoint(p)["rules"]=[{"allow":{"method":"tools/call","tool":"get_health"}}]
        with self.assertRaises(lab.LabError):
            lab.native_check(p,lab.ceiling())

class EntryPointTests(unittest.TestCase):
    def test_cli_demo(self):
        p=subprocess.run([sys.executable,str(lab.ROOT/"scripts/demo.py"),"--test-only"],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertIn("BEFORE: denied",p.stdout)
        self.assertIn("AFTER GET /metrics: allowed",p.stdout)
        self.assertIn("AFTER POST /deploy: denied",p.stdout)

    def test_mock_backend_would_accept_prohibited_request(self):
        # Establish the backend would accept it; a later live denial must be
        # attributable to OpenShell rather than a restrictive backend.
        server=make_server(port=0)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            url=f"http://127.0.0.1:{server.server_address[1]}"
            req=urllib.request.Request(url+"/deploy",method="POST")
            with urllib.request.urlopen(req,timeout=3) as res:
                self.assertEqual(res.status,200)
            with urllib.request.urlopen(url+"/audit",timeout=3) as res:
                self.assertEqual(json.load(res)["deploy_attempts"],1)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

if __name__=="__main__":
    unittest.main()
