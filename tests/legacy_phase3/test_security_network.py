"""Group N: security and network boundaries. Group S: source/dependency validation."""
from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
import threading
import time
import unittest

from tests.harness import EXTERNAL_CONNECTS, ROOT, Running, http, install_audit


class TestNetworkBoundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        install_audit()
        cls.gw = Running()

    @classmethod
    def tearDownClass(cls):
        cls.gw.stop()

    def test_n4_full_suite_generates_no_external_connections(self):
        """Run a representative mix of requests; in-process audit hook records
        every socket.connect to a non-loopback address. Expect none."""
        before = len(EXTERNAL_CONNECTS)
        http("GET", self.gw.base + "/health")
        http("POST", self.gw.base + "/v1/messages",
             {"model": "m", "max_tokens": 16, "messages": [{"role": "user", "content": "x"}]})
        http("POST", self.gw.base + "/v1/chat/completions",
             {"model": "m", "messages": [{"role": "user", "content": "x"}]})
        http("POST", self.gw.base + "/v1/responses", {"model": "m", "input": "x"})
        from tests.harness import SSEStream
        SSEStream(self.gw.base + "/v1/messages",
                  {"model": "m", "max_tokens": 16, "stream": True,
                   "messages": [{"role": "user", "content": "x"}], "_scenario": "text_stream"}).read_all()
        time.sleep(0.2)
        self.assertEqual(EXTERNAL_CONNECTS[before:], [],
                         f"unexpected external connections: {EXTERNAL_CONNECTS[before:]}")

    def test_n5_no_hidden_provider_fallback(self):
        gw = Running()
        try:
            gw.gw.upstream_name = "none"
            gw.gw.mock = None
            s, b = http("POST", gw.base + "/v1/messages",
                        {"model": "m", "max_tokens": 16, "messages": [{"role": "user", "content": "x"}]})
            self.assertEqual(s, 503)
            self.assertIn("upstream_unavailable", json.dumps(b))
        finally:
            gw.stop()

    def test_n6_no_shell_execution_surface(self):
        """No route accepts a command; a payload-shaped like a shell command is
        treated as data and cannot execute. Sentinel file must not appear."""
        sentinel = os.path.join(ROOT, "reports", "tmp", "pwned_marker.txt")
        os.makedirs(os.path.dirname(sentinel), exist_ok=True)
        if os.path.exists(sentinel):
            os.unlink(sentinel)
        payload = f"touch {sentinel}"
        http("POST", self.gw.base + "/v1/messages",
             {"model": "m", "max_tokens": 16, "messages": [{"role": "user", "content": payload}]})
        http("POST", self.gw.base + "/v1/chat/completions",
             {"model": "m", "messages": [{"role": "user", "content": payload}]})
        time.sleep(0.2)
        self.assertFalse(os.path.exists(sentinel), "a shell payload created a file")

    def test_n7_session_api_does_not_expose_history(self):
        s, health = http("GET", self.gw.base + "/health")
        self.assertNotIn("history", json.dumps(health))
        self.assertNotIn("messages", json.dumps(health))

    def test_n8_gateway_state_is_outside_user_project_files(self):
        """The gateway keeps state in memory only; nothing writes conversation
        content to disk by default. Verify no new files appeared under ROOT."""
        def snapshot():
            out = set()
            for base, _dirs, files in os.walk(ROOT):
                if any(x in base for x in (".git", "__pycache__", "reports/tmp")):
                    continue
                for f in files:
                    out.add(os.path.join(base, f))
            return out
        before = snapshot()
        http("POST", self.gw.base + "/v1/messages",
             {"model": "m", "max_tokens": 16, "messages": [{"role": "user", "content": "SECRET_CONTENT_123"}]})
        time.sleep(0.1)
        after = snapshot()
        new = after - before
        self.assertEqual(new, set(), f"gateway wrote files: {new}")


class TestSourceValidation(unittest.TestCase):
    def test_s1_stdlib_only_at_import_time(self):
        """Every module the gateway imports at runtime must be in the stdlib."""
        src = os.path.join(ROOT, "src", "gateway")
        third_party = set()
        for base, _d, files in os.walk(src):
            for f in files:
                if not f.endswith(".py"):
                    continue
                tree = ast.parse(open(os.path.join(base, f)).read())
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for a in node.names:
                            third_party.add(a.name.split(".")[0])
                    elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                        third_party.add(node.module.split(".")[0])
        stdlib = set(sys.stdlib_module_names) | {"gateway"}
        offenders = {m for m in third_party if m not in stdlib}
        self.assertEqual(offenders, set(), f"non-stdlib imports: {offenders}")

    def test_s2_no_arena_api_strings(self):
        pattern = re.compile(r"api\.arena\.ai|arena\.ai/api|api\.anthropic\.com|api\.openai\.com")
        hits = []
        for base, _d, files in os.walk(os.path.join(ROOT, "src")):
            for f in files:
                if f.endswith(".py"):
                    p = os.path.join(base, f)
                    for i, line in enumerate(open(p), 1):
                        if pattern.search(line):
                            hits.append(f"{p}:{i}: {line.strip()}")
        self.assertEqual(hits, [], f"forbidden endpoints referenced in source: {hits}")

    def test_s3_requirements_runtime_empty(self):
        text = open(os.path.join(ROOT, "requirements.txt")).read()
        runtime = [l for l in text.splitlines() if l.strip() and not l.strip().startswith("#")]
        # Only the dev-test SDK pins should appear; no runtime deps.
        self.assertTrue(all("==" in l for l in runtime))
        self.assertIn("DEV/TEST ONLY", text)

    def test_s4_binds_loopback_only(self):
        from gateway.config import Config
        for host in ("0.0.0.0", "192.168.1.5", "::"):
            with self.assertRaises(ValueError):
                Config(host=host).validate()

    def test_s5_secret_redaction(self):
        from gateway.auth import redact
        out = redact("Authorization: Bearer sk-live-abc123 and x-api-key: k-999", ["sk-live-abc123"])
        self.assertNotIn("sk-live-abc123", out)
        self.assertIn("[REDACTED]", out)


if __name__ == "__main__":
    unittest.main()
