"""Security posture checks (§11 + tokens).

Group A (stdlib). Covers loopback binding, token handling (file/env, not argv),
sanitized logging, no shell/file execution inside the gateway, and zero egress.
"""
from __future__ import annotations

import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest

from .base import ADMIN, TOKEN, run_gateway, stop_gateway
from gateway.config import Config
from gateway.tokens import TokenFileError, generate_token, read_token_file, write_token_file


class TokenHandling(unittest.TestCase):
    def test_generated_token_has_enough_entropy(self):
        t = generate_token()
        self.assertGreaterEqual(len(t), 32)
        self.assertNotEqual(t, generate_token())

    def test_token_file_roundtrip_and_permissions(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "token")
            write_token_file(p, "secret-token-value")
            self.assertEqual(read_token_file(p), "secret-token-value")
            if os.name == "nt":
                # Verify the owner-only DACL via the gateway's own Win32 check
                # instead of shelling to PowerShell Get-Acl: non-interactive
                # powershell.exe cannot always load Microsoft.PowerShell.Security
                # (Phase 11 Group A error), while the ctypes check is exact.
                from gateway._windows_acl import is_private
                with open(p, "rb") as f:
                    self.assertTrue(is_private(f.fileno()))
            else:
                self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o600)

    def test_world_readable_token_file_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "token")
            with open(p, "w") as f:
                f.write("x" * 40)
            if os.name != "nt":
                os.chmod(p, 0o644)
            with self.assertRaises(TokenFileError):
                read_token_file(p)

    def test_empty_token_file_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "token")
            write_token_file(p, "")
            with self.assertRaises(TokenFileError):
                read_token_file(p)

    def test_cli_accepts_token_file_not_just_argv(self):
        proc = subprocess.run([sys.executable, "-m", "gateway", "--help"],
                              capture_output=True, text=True, check=True, timeout=10,
                              env={**os.environ, "PYTHONPATH": "src"})
        self.assertIn("--token-file", proc.stdout)
        self.assertIn("--admin-token-file", proc.stdout)


class BindingAndIsolation(unittest.TestCase):
    def test_non_loopback_bind_refused(self):
        for host in ("0.0.0.0", "192.168.1.10", "::"):
            cfg = Config(host=host, tokens=["t"])
            with self.assertRaises(ValueError):
                cfg.validate()

    def test_loopback_variants_allowed(self):
        for host in ("127.0.0.1", "localhost", "::1"):
            Config(host=host, tokens=["t"]).validate()

    def test_upstream_none_is_explicit_not_a_fallback(self):
        gw, base = run_gateway("none")
        try:
            from tests.harness import http
            code, body = http("POST", base + "/v1/messages", {
                "model": "m", "max_tokens": 4,
                "messages": [{"role": "user", "content": "hi"}]})
            self.assertEqual(code, 503)
            self.assertIn("no upstream", json.dumps(body).lower())
        finally:
            stop_gateway(gw)

    def test_unknown_upstream_rejected_at_startup(self):
        with self.assertRaises(ValueError):
            Config(tokens=["t"], upstream="arena").validate()


class SanitizedLogging(unittest.TestCase):
    def test_logs_redact_tokens(self):
        from gateway.auth import redact
        line = f"auth header Bearer {TOKEN} and x-api-key: {ADMIN}"
        out = redact(line, [TOKEN, ADMIN])
        self.assertNotIn(TOKEN, out)
        self.assertNotIn(ADMIN, out)

    def test_heuristic_redaction_without_known_secret_list(self):
        from gateway.auth import redact
        out = redact("Authorization: Bearer abcDEF1234567890xyz", [])
        self.assertNotIn("abcDEF1234567890xyz", out)

    def test_gateway_never_logs_request_bodies(self):
        """The handler logs request lines only; assert no body content in a live run."""
        gw, base = run_gateway("lab")
        buf = io.StringIO()
        gw.quiet = False
        gw.log = lambda m: buf.write(m + "\n")
        try:
            from tests.harness import http
            http("POST", base + "/v1/messages", {"model": "lab-mock-claude", "max_tokens": 8,
                                                  "messages": [{"role": "user",
                                                                "content": "SUPER_SECRET_MARKER"}]})
            self.assertNotIn("SUPER_SECRET_MARKER", buf.getvalue(),
                             "message content must never reach the log")
        finally:
            stop_gateway(gw)


class NoExecutionSurface(unittest.TestCase):
    def test_gateway_has_no_shell_or_eval_calls(self):
        """Defence in depth: the gateway package must not shell out or eval anything."""
        import re
        bad = re.compile(r"\b(os\.system|subprocess\.(run|Popen|call|check_output)|"
                         r"os\.popen|eval\(|exec\()\b")
        offenders = []
        for root, _dirs, files in os.walk("src/gateway"):
            for f in files:
                if f.endswith(".py"):
                    p = os.path.join(root, f)
                    with open(p) as fh:
                        src = fh.read()
                    for m in bad.finditer(src):
                        # V10: the sole permitted subprocess launch is the
                        # fixed owned stdio worker, never a client tool executor.
                        if (p.replace(os.sep, "/") == "src/gateway/upstream/worker.py"
                                and m.group(0) == "subprocess.Popen"):
                            self.assertEqual(src.count("subprocess.Popen("), 1)
                            self.assertNotIn("shell=True", src)
                            self.assertIn("'gateway.upstream.owned_worker'", src)
                            continue
                        offenders.append(f"{p}: {m.group(0)}")
        self.assertEqual(offenders, [], f"unexpected execution surface: {offenders}")

    def test_no_network_client_capability_in_gateway(self):
        """The gateway only answers HTTP; it must not open outbound connections."""
        import re
        bad = re.compile(r"\b(urllib\.request|requests\.|http\.client|socket\.create_connection)\b")
        offenders = []
        for root, _dirs, files in os.walk("src/gateway"):
            for f in files:
                if f.endswith(".py"):
                    p = os.path.join(root, f)
                    with open(p) as fh:
                        src = fh.read()
                    for m in bad.finditer(src):
                        offenders.append(f"{p}: {m.group(0)}")
        self.assertEqual(offenders, [])

    def test_no_absolute_user_paths_in_source(self):
        offenders = []
        for root, _dirs, files in os.walk("src/gateway"):
            for f in files:
                if f.endswith(".py"):
                    p = os.path.join(root, f)
                    with open(p) as fh:
                        src = fh.read()
                    for marker in ("/home/user", "/tmp/", "C:\\\\Users"):
                        if marker in src:
                            offenders.append(f"{p}: {marker}")
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
