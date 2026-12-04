"""Review item 11: HTTP/transport hardening.

Group A (stdlib). Raw sockets are used deliberately: most of these cases cannot
be produced with a well-behaved client library.
"""
from __future__ import annotations

import json
import socket
import threading
import time
import unittest

from .base import ADMIN, TOKEN, run_gateway, stop_gateway


def raw(host, port, request: bytes, read_timeout=10.0) -> bytes:
    s = socket.create_connection((host, port), timeout=5)
    try:
        s.sendall(request)
        s.settimeout(read_timeout)
        chunks = []
        while True:
            try:
                c = s.recv(65536)
            except socket.timeout:
                break
            if not c:
                break
            chunks.append(c)
            if b"\r\n\r\n" in b"".join(chunks) and len(b"".join(chunks)) > 0:
                # best-effort: stop once headers + declared body are in
                pass
        return b"".join(chunks)
    finally:
        s.close()


class HttpHardening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw, cls.base = run_gateway("lab", max_body_bytes=64 * 1024,
                                       max_tool_arg_bytes=4096,
                                       request_body_timeout_seconds=1.5,
                                       read_timeout_seconds=3.0,
                                       max_concurrent=8)
        cls.host, cls.port = "127.0.0.1", int(cls.base.rsplit(":", 1)[1])

    @classmethod
    def tearDownClass(cls):
        stop_gateway(cls.gw)

    def _req(self, extra_headers, body=b"{}", path="/v1/messages", auth=True):
        h = f"POST {path} HTTP/1.1\r\nHost: localhost\r\nContent-Type: application/json\r\n"
        if auth:
            h += f"Authorization: Bearer {TOKEN}\r\n"
        h += extra_headers + "\r\n"
        return h.encode() + body

    def _status(self, req_bytes, **kw):
        resp = raw(self.host, self.port, req_bytes, **kw)
        line = resp.split(b"\r\n", 1)[0]
        try:
            return int(line.split()[1]), resp
        except (IndexError, ValueError):
            return None, resp

    # ---- Content-Length / Transfer-Encoding ------------------------------
    def test_duplicate_content_length_rejected(self):
        body = b'{"model":"m"}'
        req = self._req(f"Content-Length: {len(body)}\r\nContent-Length: {len(body)}\r\n", body)
        code, _ = self._status(req)
        self.assertEqual(code, 400)

    def test_conflicting_content_length_rejected(self):
        body = b'{"model":"m"}'
        req = self._req(f"Content-Length: {len(body)}\r\nContent-Length: 99999\r\n", body)
        code, _ = self._status(req)
        self.assertEqual(code, 400)

    def test_transfer_encoding_rejected(self):
        req = self._req("Transfer-Encoding: chunked\r\n", b"0\r\n\r\n")
        code, _ = self._status(req)
        self.assertEqual(code, 400)

    def test_non_numeric_content_length_rejected(self):
        req = self._req("Content-Length: abc\r\n", b"")
        code, _ = self._status(req)
        self.assertEqual(code, 400)

    # ---- body encoding ----------------------------------------------------
    def test_malformed_json_rejected(self):
        body = b'{"model": '
        req = self._req(f"Content-Length: {len(body)}\r\n", body)
        code, resp = self._status(req)
        self.assertEqual(code, 400)
        self.assertIn(b"invalid_json", resp)

    def test_invalid_utf8_rejected(self):
        body = b'{"model":"m","x":"\xff\xfe"}'
        req = self._req(f"Content-Length: {len(body)}\r\n", body)
        code, resp = self._status(req)
        self.assertEqual(code, 400)
        self.assertIn(b"invalid_utf8", resp)

    def test_oversized_body_rejected_with_413(self):
        big = b"{" + b'"pad":"' + b"A" * (128 * 1024) + b'"}'
        req = self._req(f"Content-Length: {len(big)}\r\n", big)
        code, resp = self._status(req)
        self.assertEqual(code, 413)
        self.assertIn(b"request_too_large", resp)

    def test_deeply_nested_json_does_not_crash(self):
        payload = json.dumps({"model": "m", "a": [[[[[[[[[[1]]]]]]]]]]})
        body = payload.encode()
        req = self._req(f"Content-Length: {len(body)}\r\n", body)
        code, _ = self._status(req)
        self.assertIn(code, (200, 400), "must answer, not drop the connection")

    # ---- oversized tool arguments -----------------------------------------
    def test_oversized_tool_arguments_withheld(self):
        from tests.harness import SSEStream
        # the oversized-argument script lives in the `mock` fixture adapter
        gw2, base2 = run_gateway("mock", max_tool_arg_bytes=4096)
        self.addCleanup(lambda: stop_gateway(gw2))
        tools = [{"name": "fixture_read", "input_schema": {
            "type": "object", "properties": {"key": {"type": "string"}, "nonce": {"type": "string"}}}}]
        st = SSEStream(base2 + "/v1/messages", {
            "model": "mock-claude-model", "max_tokens": 16, "stream": True,
            "messages": [{"role": "user", "content": "x"}], "tools": tools,
            "_scenario": "huge_args"}, token=TOKEN)
        st.read_all()
        blob = "".join(json.dumps(f[2]) for f in st.frames)
        blocks = [f[2]["content_block"]["type"] for f in st.frames if f[1] == "content_block_start"]
        self.assertNotIn("tool_use", blocks)
        self.assertIn("tool_arguments_too_large", blob)

    # ---- slow bodies terminated by real timeouts --------------------------
    def test_slow_body_terminated_by_timeout(self):
        body = b'{"model":"m","pad":"' + b"B" * 2000 + b'"}'
        h = (f"POST /v1/messages HTTP/1.1\r\nHost: localhost\r\nContent-Type: application/json\r\n"
             f"Authorization: Bearer {TOKEN}\r\nContent-Length: {len(body)}\r\n\r\n").encode()
        s = socket.create_connection((self.host, self.port), timeout=5)
        try:
            s.sendall(h + body[:10])       # stall mid-body
            s.settimeout(8.0)
            start = time.monotonic()
            data = b""
            while True:
                c = s.recv(65536)
                if not c:
                    break
                data += c
                if b"\r\n\r\n" in data:
                    break
            elapsed = time.monotonic() - start
            self.assertLess(elapsed, 7.0, "server must cut the connection itself")
            self.assertIn(b"408", data.split(b"\r\n", 1)[0])
        finally:
            s.close()

    # ---- credentials -------------------------------------------------------
    def test_missing_token_rejected(self):
        body = b'{"model":"m","max_tokens":4,"messages":[{"role":"user","content":"x"}]}'
        req = self._req(f"Content-Length: {len(body)}\r\n", body, auth=False)
        code, _ = self._status(req)
        self.assertEqual(code, 401)

    def test_user_token_cannot_reach_admin_routes(self):
        body = b"{}"
        req = self._req(f"Content-Length: {len(body)}\r\n",
                        body, path="/v1/gateway/sessions/x/cancel")
        code, _ = self._status(req)
        self.assertEqual(code, 401)

    def test_admin_token_accepted_on_admin_route(self):
        body = b"{}"
        req = self._req(f"Content-Length: {len(body)}\r\n", body,
                        path="/v1/gateway/sessions/x/cancel", auth=False)
        req = req.replace(b"\r\n\r\n", f"\r\nAuthorization: Bearer {ADMIN}\r\n\r\n".encode())
        code, _ = self._status(req)
        self.assertEqual(code, 200)

    def test_admin_routes_404_when_no_admin_token_configured(self):
        gw2, base2 = run_gateway("lab", admin_tokens=[])
        try:
            body = b"{}"
            req = (f"POST /v1/gateway/sessions/x/cancel HTTP/1.1\r\nHost: localhost\r\n"
                   f"Content-Type: application/json\r\nAuthorization: Bearer {TOKEN}\r\n"
                   f"Content-Length: {len(body)}\r\n\r\n").encode() + body
            port2 = int(base2.rsplit(":", 1)[1])
            resp = raw("127.0.0.1", port2, req)
            self.assertIn(b"404", resp.split(b"\r\n", 1)[0])
        finally:
            stop_gateway(gw2)

    def test_token_never_echoed_in_error_bodies(self):
        body = b'{"model":"m"}'
        req = self._req(f"Content-Length: {len(body)}\r\n", body, path="/nope")
        code, resp = self._status(req)
        self.assertNotIn(TOKEN.encode(), resp)
        self.assertNotIn(ADMIN.encode(), resp)

    # ---- concurrency caps ---------------------------------------------------
    def test_thread_cap_enforced(self):
        """Open more connections than max_concurrent; excess get 503, the gateway
        keeps answering afterwards (bounded thread budget, no crash)."""
        held = []
        body = b'{"model":"m","max_tokens":4,"messages":[{"role":"user","content":"x"}]}'
        h = (f"POST /v1/messages HTTP/1.1\r\nHost: localhost\r\nContent-Type: application/json\r\n"
             f"Authorization: Bearer {TOKEN}\r\nContent-Length: {len(body)}\r\n\r\n").encode()
        try:
            for _ in range(20):
                s = socket.create_connection((self.host, self.port), timeout=2)
                s.sendall(h)             # headers then stall: holds a worker slot
                held.append(s)
                time.sleep(0.02)
            time.sleep(0.3)
            # with every slot held, a new connection must be refused cleanly (503),
            # never accepted into an unbounded thread.
            overflow = raw(self.host, self.port,
                           b"GET /health HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n", 5)
            self.assertIn(b"503", overflow.split(b"\r\n", 1)[0])
        finally:
            for s in held:
                try:
                    s.close()
                except OSError:
                    pass
        # after releasing the slots the gateway must serve normally again
        deadline = time.monotonic() + 5
        code = None
        while time.monotonic() < deadline:
            health = raw(self.host, self.port,
                         b"GET /health HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n", 5)
            line = health.split(b"\r\n", 1)[0]
            if b" 200 " in line or line.endswith(b"200"):
                code = 200
                break
            time.sleep(0.1)
        self.assertEqual(code, 200, "gateway must recover once slots are released")


if __name__ == "__main__":
    unittest.main()
