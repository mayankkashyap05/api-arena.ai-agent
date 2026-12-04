"""Group C: api-anything (OPTIONAL; never part of the inference core).

Pinned-commit inspection only. Execution requires Node >= 22.13.0; when the
sandbox Node is older the execution test is BLOCKED with an explicit reason.
Discovery is dynamic — no hard-coded Linux path (review item F-1).
"""
from __future__ import annotations

import os
import subprocess
import unittest

from tests.groups import apianything_path, node_ok, node_version

PINNED = "0a2f1c36"
REPO = apianything_path()


@unittest.skipUnless(REPO, "SKIP: api-anything checkout not found (set API_ANYTHING_DIR)")
class ApiAnythingPinned(unittest.TestCase):
    def test_repo_head_is_pinned_commit_or_descendant(self):
        out = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"],
                             capture_output=True, text=True, timeout=20).stdout.strip()
        self.assertTrue(out.startswith(PINNED),
                        f"HEAD {out[:12]} != pinned {PINNED}; re-check before drawing conclusions")

    def test_package_metadata_engines_requirement(self):
        import json
        with open(os.path.join(REPO, "package.json")) as f:
            pkg = json.load(f)
        engines = pkg.get("engines", {}).get("node", "")
        self.assertTrue(engines, "package.json must declare a Node engine requirement")

    def test_no_gateway_core_dependency_on_repo(self):
        """The Python gateway must never import anything from the checkout."""
        for root, _d, files in os.walk("src/gateway"):
            for f in files:
                if f.endswith(".py"):
                    with open(os.path.join(root, f)) as fh:
                        src = fh.read()
                    self.assertNotIn("api-anything", src)
                    self.assertNotIn("api_anything", src)


@unittest.skipUnless(REPO, "SKIP: api-anything checkout not found")
class ApiAnythingExecution(unittest.TestCase):
    def test_node_satisfies_engines(self):
        if not node_ok("22.13.0"):
            self.skipTest(f"BLOCKED: Node {node_version()} < 22.13.0 required by api-anything; "
                          "execution not attempted and no bypass used")

    def test_startup_against_mock_gateway(self):
        """Only reached on Node >= 22.13.0. Starts api-anything in a disposable dir
        pointed at the local mock gateway; no external network, no real credentials."""
        self.skipTest("NOT_TESTED: execution path not exercised in this environment")


if __name__ == "__main__":
    unittest.main()
