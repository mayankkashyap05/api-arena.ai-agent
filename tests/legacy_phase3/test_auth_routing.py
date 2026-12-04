"""Group B: HTTP routing. Group C: authentication. Group N: security basics."""
from __future__ import annotations

import json
import unittest

from tests.harness import TOKEN, Running, http


class TestAuthAndRouting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw = Running()

    @classmethod
    def tearDownClass(cls):
        cls.gw.stop()

    # B ------------------------------------------------------------ routing
    def test_b1_health_no_auth(self):
        s, b = http("GET", self.gw.base + "/health", token=None)
        self.assertEqual(s, 200)
        self.assertTrue(b["ok"])
        self.assertTrue(b["is_mock"])
        self.assertFalse(b["upstream"]["is_real_model"])

    def test_b2_models_requires_auth(self):
        s, _ = http("GET", self.gw.base + "/v1/models", token=None)
        self.assertEqual(s, 401)

    def test_b3_models_ok(self):
        s, b = http("GET", self.gw.base + "/v1/models")
        self.assertEqual(s, 200)
        self.assertEqual(b["object"], "list")
        self.assertIn("mock-claude-model", [m["id"] for m in b["data"]])

    def test_b4_unknown_route_404(self):
        s, b = http("POST", self.gw.base + "/v1/nope", {})
        self.assertEqual(s, 404)
        self.assertIn("error", b)

    def test_b5_head_api_hello_probe(self):
        import urllib.request
        req = urllib.request.Request(self.gw.base + "/api/hello", method="HEAD")
        with urllib.request.urlopen(req, timeout=5) as r:
            self.assertEqual(r.status, 200)

    def test_b6_response_retrieval_not_implemented(self):
        s, b = http("GET", self.gw.base + "/v1/responses/resp_123")
        self.assertEqual(s, 400)
        self.assertIn("unsupported_feature", json.dumps(b))

    def test_b7_count_tokens_estimate(self):
        s, b = http("POST", self.gw.base + "/v1/messages/count_tokens",
                    {"model": "m", "messages": [{"role": "user", "content": "hello world"}]})
        self.assertEqual(s, 200)
        self.assertGreater(b["input_tokens"], 0)

    # C -------------------------------------------------------- authentication
    def test_c1_missing_credentials(self):
        s, b = http("POST", self.gw.base + "/v1/messages", {}, token=None)
        self.assertEqual(s, 401)
        self.assertEqual(b["type"], "error")
        self.assertEqual(b["error"]["type"], "authentication_error")

    def test_c2_wrong_bearer(self):
        s, b = http("POST", self.gw.base + "/v1/messages", {}, token="wrong-token")
        self.assertEqual(s, 401)

    def test_c3_correct_bearer(self):
        s, b = http("POST", self.gw.base + "/v1/messages",
                    {"model": "m", "max_tokens": 16, "messages": [{"role": "user", "content": "hi"}]})
        self.assertEqual(s, 200)

    def test_c4_x_api_key_accepted(self):
        s, b = http("POST", self.gw.base + "/v1/messages",
                    {"model": "m", "max_tokens": 16, "messages": [{"role": "user", "content": "hi"}]},
                    token=None, headers={"x-api-key": TOKEN})
        self.assertEqual(s, 200)

    def test_c5_conflicting_credentials(self):
        s, b = http("POST", self.gw.base + "/v1/messages",
                    {"model": "m", "max_tokens": 16, "messages": [{"role": "user", "content": "hi"}]},
                    token="one", headers={"x-api-key": "two"})
        self.assertEqual(s, 400)
        self.assertIn("conflicting_credentials", json.dumps(b))

    def test_c6_non_bearer_scheme_rejected(self):
        s, b = http("POST", self.gw.base + "/v1/messages", {},
                    token=None, headers={"Authorization": "Basic abc"})
        self.assertEqual(s, 401)

    def test_c7_failed_auth_creates_no_session(self):
        http("POST", self.gw.base + "/v1/messages", {}, token="bad", headers={"X-Gateway-Session": "sess_attack"})
        s, b = http("GET", self.gw.base + "/health")
        # Session store has no public list endpoint; assert via cancel 404.
        s2, b2 = http("POST", self.gw.base + "/v1/gateway/sessions/sess_attack/cancel", {})
        self.assertEqual(s2, 404)

    def test_c8_token_not_in_error_bodies(self):
        s, b = http("POST", self.gw.base + "/v1/messages", {}, token="wrong-" + TOKEN)
        self.assertNotIn(TOKEN, json.dumps(b))

    # N ---------------------------------------------------------- security
    def test_n1_refuses_non_loopback_bind(self):
        from gateway.config import Config
        c = Config(host="0.0.0.0")
        with self.assertRaises(ValueError):
            c.validate()

    def test_n2_no_chunked_body_accepted(self):
        import http.client
        conn = http.client.HTTPConnection("127.0.0.1", self.gw.port, timeout=5)
        conn.putrequest("POST", "/v1/messages")
        conn.putheader("Authorization", f"Bearer {TOKEN}")
        conn.putheader("Transfer-Encoding", "chunked")
        conn.endheaders()
        conn.send(b"5\r\nhello\r\n0\r\n\r\n")
        r = conn.getresponse()
        self.assertEqual(r.status, 400)
        conn.close()

    def test_n3_body_too_large(self):
        big = b'{"model":"m","messages":[' + b" " * (1024 * 1024 + 10) + b"]}"
        s, b = http("POST", self.gw.base + "/v1/messages", body=big)
        self.assertEqual(s, 413)


if __name__ == "__main__":
    unittest.main()
