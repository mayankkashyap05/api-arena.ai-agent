"""Phase 4F: API Anything integration against project-owned local fixtures.

Everything here talks only to fixtures/local_api/fixture_server.py (loopback,
harmless, nonce-bound) through a locally built api-anything checkout pinned to
the commit named in tests/phase4a/api_anything_support.py. When the checkout,
its build, or Node >= 22.13.0 is unavailable the tests SKIP with the reason --
a skip is never reported as a pass.

Evidence produced when the run is available:
  * real tier-1 HTTP calls (CLI and MCP) whose responses carry the fixture's
    per-process start nonce -- proving a live loopback call, not a canned one
  * error propagation from the fixture's deliberate HTTP 500
  * the fixture's sanitized request log: query key names and body SHA-256
    digests only, never raw bodies
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest

from tests.phase4a.api_anything_support import (
    PINNED_COMMIT,
    build_spec,
    checkout_root,
    node_version,
    version_at_least,
)

FIXTURE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                       "fixtures", "local_api", "fixture_server.py")


class ApiAnythingFixtureBase(unittest.TestCase):
    """Starts the owned fixture and builds a scoped api-anything environment."""

    repo = ""
    repo_reason = ""
    node = ""
    node_version = ""

    @classmethod
    def setUpClass(cls):
        cls.node, cls.node_version = node_version()
        cls.repo = checkout_root()
        if not version_at_least(cls.node_version):
            raise unittest.SkipTest(f"Node >= 22.13.0 required, found {cls.node_version or 'none'}")
        if not cls.repo:
            raise unittest.SkipTest("api-anything checkout not found (set API_ANYTHING_DIR)")
        head = subprocess.run(["git", "-C", cls.repo, "rev-parse", "HEAD"],
                              capture_output=True, text=True, timeout=20).stdout.strip()
        if head != PINNED_COMMIT:
            raise unittest.SkipTest(f"checkout HEAD {head[:12]} != pinned {PINNED_COMMIT[:12]}")
        if not os.path.isfile(os.path.join(cls.repo, "dist", "cli.js")):
            raise unittest.SkipTest("dist/cli.js missing; run `npm ci` in the checkout")

    def setUp(self):
        super().setUp()
        self._tmp = tempfile.TemporaryDirectory(prefix="arena-4f-")
        self.home = os.path.join(self._tmp.name, "home")
        sites = os.path.join(self.home, "sites")
        os.makedirs(sites)
        self.request_log = os.path.join(self._tmp.name, "fixture-requests.jsonl")
        self.proc = subprocess.Popen([sys.executable, FIXTURE, "--port", "0",
                                      "--request-log", self.request_log],
                                     stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True)
        line = self.proc.stdout.readline()
        self.fixture = json.loads(line)
        self.port = int(self.fixture["url"].rsplit(":", 1)[1])
        spec = build_spec(str(self.port))
        with open(os.path.join(sites, "local-fixture.json"), "w", encoding="utf-8") as f:
            json.dump(spec, f)
        self.addCleanup(self._tmp.cleanup)
        self.addCleanup(self._stop_fixture)

    def _stop_fixture(self):
        self.proc.terminate()
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        self.proc.communicate(timeout=5)

    def env(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GATEWAY_")}
        env.update({"API_ANYTHING_HOME": self.home, "API_ANYTHING_LOCAL_ONLY": "1",
                    "ARENA_LOCAL_FIXTURE_REQUEST_LOG": self.request_log})
        return env

    def cli(self, args, timeout=90):
        proc = subprocess.run([self.node, os.path.join(self.repo, "dist", "cli.js"), *args],
                              capture_output=True, text=True, timeout=timeout,
                              env=self.env(), cwd=self.repo)
        payload = None
        for line in (proc.stdout or "").splitlines():
            line = line.strip()
            if line.startswith("{"):
                try:
                    parsed = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(parsed, dict) and "ok" in parsed:
                    payload = parsed
        return proc.returncode, payload

    def log_entries(self):
        if not os.path.exists(self.request_log):
            return []
        with open(self.request_log, encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]



class ApiAnythingCliContracts(ApiAnythingFixtureBase):
    """CLI tier-1 execution against the owned fixture (VERIFIED_RUNTIME when run)."""

    def test_health_returns_fixture_nonce(self):
        code, payload = self.cli(["call", "local-fixture", "health", "--max-tier", "1"])
        self.assertEqual(code, 0)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["nonce"], self.fixture["nonce"])

    def test_value_answer(self):
        code, payload = self.cli(["call", "local-fixture", "value", "key=answer", "--max-tier", "1"])
        self.assertEqual(code, 0)
        self.assertEqual(payload["data"]["value"], 42)
        self.assertEqual(payload["data"]["nonce"], self.fixture["nonce"])

    def test_echo_posts_real_body(self):
        message = f"hello-{os.urandom(4).hex()}"
        code, payload = self.cli(["call", "local-fixture", "echo", f"message={message}", "--max-tier", "1"])
        self.assertEqual(code, 0)
        self.assertEqual(payload["data"]["echoed"]["message"], message)

    def test_error_propagation_from_fixture_500(self):
        code, payload = self.cli(["call", "local-fixture", "failure", "--max-tier", "1"])
        self.assertEqual(code, 1)
        self.assertFalse(payload["ok"])
        self.assertIn("HTTP 500", payload["reason"])
        self.assertIn("deliberate_failure", payload["reason"])

    def test_unknown_operation_fails_cleanly(self):
        code, payload = self.cli(["call", "local-fixture", "does_not_exist", "--max-tier", "1"])
        self.assertEqual(code, 1)
        self.assertFalse(payload["ok"])

    def test_missing_required_param_fails_cleanly(self):
        code, payload = self.cli(["call", "local-fixture", "value", "--max-tier", "1"])
        self.assertEqual(code, 1)
        self.assertIn("missing required param", payload["reason"])


class ApiAnythingRequestLogContracts(ApiAnythingFixtureBase):
    """The fixture's own sanitized request log proves what the CLI actually sent."""

    def test_log_records_paths_and_hashed_bodies_only(self):
        self.cli(["call", "local-fixture", "health", "--max-tier", "1"])
        self.cli(["call", "local-fixture", "value", "key=answer", "--max-tier", "1"])
        self.cli(["call", "local-fixture", "echo", "message=abc", "--max-tier", "1"])
        entries = self.log_entries()
        paths = [e["path"] for e in entries]
        self.assertIn("/health", paths)
        self.assertIn("/fixture/value", paths)
        echo = [e for e in entries if e["path"] == "/fixture/echo"]
        self.assertTrue(echo)
        self.assertEqual(echo[0]["method"], "POST")
        self.assertEqual(len(echo[0]["body_sha256"]), 64)
        for entry in entries:
            self.assertNotIn("body", entry)          # sanitized: digest only, never raw


class ApiAnythingMcpContracts(ApiAnythingFixtureBase):
    """The pinned api-anything MCP stdio surface, scoped to the owned site only."""

    def test_mcp_surface_lists_and_calls_owned_ops(self):
        proc = subprocess.Popen(
            [self.node, os.path.join(self.repo, "dist", "cli.js"), "mcp",
             "--sites", "local-fixture", "--no-learn"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, env=self.env(), cwd=self.repo)
        def cleanup_mcp():
            if proc.poll() is None:
                proc.terminate()
            proc.communicate(timeout=5)
        self.addCleanup(cleanup_mcp)

        def rpc(obj, timeout=60):
            proc.stdin.write(json.dumps(obj) + "\n")
            proc.stdin.flush()
            if "id" not in obj:
                return None
            deadline = time.time() + timeout
            while time.time() < deadline:
                line = proc.stdout.readline()
                if not line:
                    raise RuntimeError("api-anything mcp closed the stream")
                line = line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if msg.get("id") == obj["id"]:
                    return msg
            raise RuntimeError("api-anything mcp reply timeout")

        init = rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                    "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                               "clientInfo": {"name": "arena-gateway-lab", "version": "0"}}})
        self.assertEqual(init["result"]["serverInfo"]["name"], "api-anything")
        rpc({"jsonrpc": "2.0", "method": "notifications/initialized"})
        tools = rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        names = [t["name"] for t in tools["result"]["tools"]]
        self.assertIn("call_operation", names)
        self.assertIn("list_operations", names)
        called = rpc({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                      "params": {"name": "call_operation",
                                 "arguments": {"site": "local-fixture", "op": "health", "args": {}}}})
        text = "".join(c.get("text", "") for c in called["result"].get("content", []))
        self.assertIn(self.fixture["nonce"], text)

        # V10: same real MCP process, through HTTP -> private-pipe worker ->
        # structured call -> controlled client -> MCP -> owned HTTP fixture.
        from tests.phase4a.base import run_gateway, stop_gateway
        from tests.harness import http
        descriptor = next(t for t in tools["result"]["tools"] if t["name"] == "call_operation")
        gw, base = run_gateway("worker")
        self.addCleanup(stop_gateway, gw)
        body = {"model": "mock-claude-model", "max_tokens": 1024,
                "messages": [{"role": "user", "content": "owned-api-anything-health"}],
                "tools": [{"name": descriptor["name"], "input_schema": descriptor["inputSchema"]}]}
        status, reply = http("POST", base + "/v1/messages", body)
        self.assertEqual(status, 200, reply)
        calls = [b for b in reply["content"] if b["type"] == "tool_use"]
        self.assertEqual(len(calls), 1)
        call = calls[0]
        self.assertEqual(call["name"], "call_operation")
        executed = rpc({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                        "params": {"name": call["name"], "arguments": call["input"]}})["result"]
        body["messages"] += [{"role": "assistant", "content": reply["content"]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": call["id"],
                "content": executed["content"], "is_error": executed.get("isError", False)}]}]
        status, follow = http("POST", base + "/v1/messages", body)
        self.assertEqual(status, 200, follow)
        self.assertIn(self.fixture["nonce"], json.dumps(follow))
        self.assertFalse(any(b["type"] == "tool_use" for b in follow["content"]))
