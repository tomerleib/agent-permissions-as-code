import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent-demo"))
import review
import lab


class ProviderOverlayTests(unittest.TestCase):
    def setUp(self):
        self.base = {"version": 1, "network_policies": {"metadata": {"endpoints": []}}}
        self.full = copy.deepcopy(self.base)
        self.full["network_policies"]["_provider_openrouter"] = {
            "binaries": [{"path": "/usr/local/bin/opencode"}],
            "endpoints": [{"host": "openrouter.ai", "port": 443}],
        }

    def test_preserves_provider(self):
        self.assertEqual(set(review.snapshot(self.full, self.base)), {"_provider_openrouter"})

    def test_rejects_unexpected_provider_host(self):
        self.full["network_policies"]["_provider_openrouter"]["endpoints"][0]["host"] = "example.com"
        with self.assertRaises(lab.LabError):
            review.snapshot(self.full, self.base)

    def test_rejects_changed_base(self):
        self.full["network_policies"]["metadata"]["endpoints"].append({})
        with self.assertRaises(lab.LabError):
            review.snapshot(self.full, self.base)

    def test_rejects_unexpected_provider_binary(self):
        self.full["network_policies"]["_provider_openrouter"]["binaries"].append({"path": "/usr/bin/curl"})
        with self.assertRaises(lab.LabError):
            review.snapshot(self.full, self.base)
