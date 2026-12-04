"""Static checks against the API Anything baseline checkout.

Read-only. Never imports, installs, builds or runs the repository.
Runtime requirement (node >=22.13.0) is checked against the available Node.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import unittest

REPO = "/home/user/review/api-anything"
PIN = "0a2f1c362efb27bc5cc35dc770aff4bf464fbad7"


def have_repo() -> bool:
    return os.path.isdir(os.path.join(REPO, ".git"))


@unittest.skipUnless(have_repo(), "API Anything baseline checkout not present")
class TestApiAnythingStatic(unittest.TestCase):
    def test_x1_pinned_commit_matches(self):
        out = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"],
                             capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(out, PIN)

    def test_x2_version_is_0_6_1(self):
        pkg = json.load(open(os.path.join(REPO, "package.json")))
        self.assertEqual(pkg["version"], "0.6.1")
        self.assertEqual(pkg["license"], "MIT")
        self.assertEqual(pkg["engines"]["node"], ">=22.13.0")

    def test_x3_stream_limits_present_and_hardcoded(self):
        src = open(os.path.join(REPO, "src", "stream.ts")).read()
        self.assertIn("export const STREAM_IDLE_MS = 3000;", src)
        self.assertIn("export const STREAM_MAX_MS = 10_000;", src)
        http_src = open(os.path.join(REPO, "src", "http.ts")).read()
        self.assertIn("export const MAX_BODY_BYTES = 32 * 1024 * 1024;", http_src)
        # not configurable via environment
        self.assertNotRegex(src + http_src, r"process\.env\.[A-Z_]*(STREAM|MAX_BODY)")

    def test_x4_serve_is_operation_http_not_inference(self):
        serve = open(os.path.join(REPO, "src", "serve.ts")).read()
        self.assertIn('`api-anything serve`', serve)
        self.assertIn("StreamableHTTPServerTransport", serve)
        # no chat/messages inference route in the serve surface
        self.assertNotIn("/v1/chat/completions", serve)
        self.assertNotIn("/v1/messages", serve)

    def test_x5_runtime_rejects_unsupported_node(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not available")
        v = subprocess.run([node, "-v"], capture_output=True, text=True).stdout.strip()
        major = int(v.lstrip("v").split(".")[0])
        # Documented fact: the available Node is older than the requirement.
        self.assertLess(major, 22, f"environment now has {v}; re-evaluate execution")

    def test_x6_no_arena_references(self):
        hits = subprocess.run(
            ["grep", "-rIl", "-E", "api\\.arena\\.ai", os.path.join(REPO, "src")],
            capture_output=True, text=True)
        self.assertEqual(hits.stdout.strip(), "")


if __name__ == "__main__":
    unittest.main()
