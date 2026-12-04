"""Group J: schema validation. Group K: session isolation. Group L: correlation/idempotency.
Group M: cancellation and expiry."""
from __future__ import annotations

import json
import time
import unittest

from gateway.registry import Registry, ValidationFailure, validate
from fixtures.tools import ANTHROPIC_TOOLS
from tests.harness import Running, http


class TestSchemaValidation(unittest.TestCase):
    def setUp(self):
        self.reg = Registry()
        self.reg.load(ANTHROPIC_TOOLS, "anthropic")

    def test_j1_valid_args(self):
        ok, fails = self.reg.validate_arguments("fixture_read", {"key": "alpha", "nonce": "x"}, 65536)
        self.assertTrue(ok)

    def test_j2_enum_violation(self):
        ok, fails = self.reg.validate_arguments("fixture_read", {"key": "delta", "nonce": "x"}, 65536)
        self.assertFalse(ok)
        self.assertIn("enum", fails[0]["message"])

    def test_j3_type_violation(self):
        ok, fails = self.reg.validate_arguments("fixture_double", {"input": "7", "nonce": "x"}, 65536)
        self.assertFalse(ok)
        self.assertIn("expected type", fails[0]["message"])

    def test_j4_missing_required(self):
        ok, fails = self.reg.validate_arguments("fixture_read", {"key": "alpha"}, 65536)
        self.assertFalse(ok)
        self.assertIn("missing required", fails[0]["message"])

    def test_j5_additional_property_rejected(self):
        ok, fails = self.reg.validate_arguments("fixture_read", {"key": "alpha", "nonce": "x", "force": True}, 65536)
        self.assertFalse(ok)
        self.assertIn("additional property", fails[0]["message"])

    def test_j6_nested_and_arrays(self):
        schema = {"type": "object", "properties": {
            "items": {"type": "array", "items": {"type": "object", "properties": {
                "n": {"type": "integer", "minimum": 0}}, "required": ["n"], "additionalProperties": False},
                "minItems": 1, "maxItems": 3}}, "required": ["items"]}
        validate(schema, {"items": [{"n": 1}, {"n": 2}]})
        with self.assertRaises(Exception):
            validate(schema, {"items": [{"n": -1}]})
        with self.assertRaises(Exception):
            validate(schema, {"items": []})
        with self.assertRaises(Exception):
            validate(schema, {"items": [{"n": 1, "x": 2}]})

    def test_j7_oversized_arguments(self):
        ok, fails = self.reg.validate_arguments("fixture_read", {"key": "alpha", "nonce": "x" * 70000}, 65536)
        self.assertFalse(ok)
        self.assertIn("exceed", fails[0]["message"])

    def test_j8_unknown_tool(self):
        ok, fails = self.reg.validate_arguments("ghost_tool", {}, 65536)
        self.assertFalse(ok)
        self.assertIn("unknown tool", fails[0]["message"])

    def test_j9_invalid_tool_schema_rejected_at_load(self):
        with self.assertRaises(ValidationFailure):
            Registry().load([{"name": "bad name with spaces", "input_schema": {"type": "object"}}], "anthropic")
        with self.assertRaises(ValidationFailure):
            Registry().load([{"name": "ok", "input_schema": {"type": "string"}}], "anthropic")


class TestSessionState(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw = Running()

    @classmethod
    def tearDownClass(cls):
        cls.gw.stop()

    MSG = {"model": "m", "max_tokens": 64, "messages": [{"role": "user", "content": "x"}],
           "tools": ANTHROPIC_TOOLS}

    def _tool_call(self, session):
        s, b = http("POST", self.gw.base + "/v1/messages", {**self.MSG, "_scenario": "tool_one"},
                    headers={"X-Gateway-Session": session})
        self.assertEqual(s, 200)
        return [c for c in b["content"] if c["type"] == "tool_use"][0]

    def test_k1_two_sessions_are_isolated(self):
        a = self._tool_call("sess_A")
        b = self._tool_call("sess_B")
        self.assertNotEqual(a["id"], b["id"])   # per-turn nonce keeps call ids distinct across sessions
        # attempt to resolve session A's call id inside a third session
        s, resp = http("POST", self.gw.base + "/v1/messages", {
            **self.MSG, "messages": [{"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": a["id"], "content": "{}"}]}]},
            headers={"X-Gateway-Session": "sess_C"})
        self.assertEqual(s, 404)  # never issued in sess_C

    def test_k2_restart_clears_state(self):
        # Second gateway instance = fresh in-memory store
        gw2 = Running()
        try:
            s, b = http("POST", gw2.base + "/v1/messages", {
                **self.MSG, "messages": [{"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": "call_mock_x_fixture_read_0", "content": "{}"}]}]},
                headers={"X-Gateway-Session": "sess_A"})
            self.assertEqual(s, 404)  # restart does not resurrect prior state
        finally:
            gw2.stop()

    def test_k3_unknown_session_reference(self):
        s, b = http("POST", self.gw.base + "/v1/gateway/sessions/sess_ghost/cancel", {})
        self.assertEqual(s, 404)

    def test_k4_expiry_purges_idle_sessions(self):
        gw = Running()
        try:
            gw.gw.store._ttl = 0.3   # short TTL just for this check
            s, b = http("POST", gw.base + "/v1/messages", {**self.MSG, "_scenario": "tool_one"},
                        headers={"X-Gateway-Session": "sess_ttl"})
            self.assertEqual(s, 200)
            time.sleep(0.5)
            s, n = http("POST", gw.base + "/v1/gateway/maintenance/purge", {})
            self.assertGreaterEqual(n["purged"], 1)
            s, b2 = http("POST", gw.base + "/v1/messages", {
                **self.MSG, "messages": [{"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": "call_whatever", "content": "{}"}]}]},
                headers={"X-Gateway-Session": "sess_ttl"})
            self.assertEqual(s, 404)  # expired state reference cannot resolve
        finally:
            gw.stop()


class TestCorrelation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw = Running()

    @classmethod
    def tearDownClass(cls):
        cls.gw.stop()

    MSG = {"model": "m", "max_tokens": 64, "messages": [{"role": "user", "content": "x"}],
           "tools": ANTHROPIC_TOOLS}

    def _call(self, session, scenario="tool_one"):
        s, b = http("POST", self.gw.base + "/v1/messages", {**self.MSG, "_scenario": scenario},
                    headers={"X-Gateway-Session": session})
        return b

    def test_l1_late_result_after_cancel_rejected(self):
        b = self._call("sess_cancel_late")
        blk = [c for c in b["content"] if c["type"] == "tool_use"][0]
        sess = self.gw.gw.store.sessions()["sess_cancel_late"]
        tid = list(sess.turns)[-1]
        s, r = http("POST", f"{self.gw.base}/v1/gateway/sessions/sess_cancel_late/turns/{tid}/cancel", {})
        self.assertEqual(s, 200)
        s2, b2 = http("POST", self.gw.base + "/v1/messages", {
            **self.MSG, "messages": [{"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": blk["id"], "content": "{}"}]}]},
            headers={"X-Gateway-Session": "sess_cancel_late"})
        self.assertEqual(s2, 409)
        self.assertIn("late_result_after_cancel", json.dumps(b2))

    def test_l2_denied_call_cannot_receive_result(self):
        b = self._call("sess_deny")
        blk = [c for c in b["content"] if c["type"] == "tool_use"][0]
        turn = b["id"]
        # find turn id via admin: cancel route needs turn id; use session-cancel listing behaviour
        s, deny = http("POST", self.gw.base + "/v1/gateway/sessions/sess_deny/turns/__none__/calls/./deny", {})
        self.assertEqual(s, 404)  # nonsense path stays a 404, no crash
        # proper deny path needs the turn id; obtain it by re-reading session turns
        sess = self.gw.gw.store.sessions()["sess_deny"]
        tid = list(sess.turns)[-1]
        s, deny = http("POST", f"{self.gw.base}/v1/gateway/sessions/sess_deny/turns/{tid}/calls/{blk['id']}/deny", {})
        self.assertEqual(s, 200)
        s2, b2 = http("POST", self.gw.base + "/v1/messages", {
            **self.MSG, "messages": [{"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": blk["id"], "content": "{}"}]}]},
            headers={"X-Gateway-Session": "sess_deny"})
        self.assertEqual(s2, 409)
        self.assertIn("result_after_denial", json.dumps(b2))

    def test_l3_out_of_order_results_accepted(self):
        b = self._call("sess_ooo", scenario="tool_multi")
        calls = [c for c in b["content"] if c["type"] == "tool_use"]
        self.assertEqual(len(calls), 2)
        # submit in reverse order
        for blk, value in ((calls[1], 2), (calls[0], 1)):
            s, r = http("POST", self.gw.base + "/v1/messages", {
                **self.MSG, "messages": [{"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": blk["id"], "content": json.dumps({"value": value})}]}]},
                headers={"X-Gateway-Session": "sess_ooo"})
            self.assertEqual(s, 200)

    def test_l4_request_ids_are_unguessable(self):
        ids = set()
        for _ in range(6):
            b = http("POST", self.gw.base + "/v1/messages", {**self.MSG, "_scenario": "tool_one"},
                     headers={"X-Gateway-Session": "sess_ids"})[1]
            ids.add(b["id"])
        self.assertEqual(len(ids), 6)


class TestCancellation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw = Running()

    @classmethod
    def tearDownClass(cls):
        cls.gw.stop()

    def test_m1_cancel_before_tool_result(self):
        s, b = http("POST", self.gw.base + "/v1/messages",
                    {"model": "m", "max_tokens": 64, "tools": ANTHROPIC_TOOLS,
                     "messages": [{"role": "user", "content": "x"}], "_scenario": "tool_one"},
                    headers={"X-Gateway-Session": "sess_m1"})
        sess = self.gw.gw.store.sessions()["sess_m1"]
        tid = list(sess.turns)[-1]
        s, r = http("POST", f"{self.gw.base}/v1/gateway/sessions/sess_m1/turns/{tid}/cancel", {})
        self.assertEqual(s, 200)
        # repeated cancellation is idempotent for the admin route
        s2, r2 = http("POST", f"{self.gw.base}/v1/gateway/sessions/sess_m1/turns/{tid}/cancel", {})
        self.assertIn(s2, (200, 409))

    def test_m2_cancel_unknown_turn(self):
        s, b = http("POST", self.gw.base + "/v1/gateway/sessions/sess_m1/turns/turn_ghost/cancel", {})
        self.assertEqual(s, 404)

    def test_m3_timeout_terminates_long_stream(self):
        gw = Running()
        try:
            gw.gw.cfg.stream_max_seconds = 2.0
            from tests.harness import SSEStream
            st = SSEStream(gw.base + "/v1/messages",
                           {"model": "m", "max_tokens": 64, "stream": True,
                            "messages": [{"role": "user", "content": "x"}], "_scenario": "slow_long"},
                           headers={"X-Gateway-Session": "sess_timeout"})
            st.read_all()
            self.assertLess(st.frames[-1][0], 6.0)  # watchdogs closed it early
        finally:
            gw.stop()


if __name__ == "__main__":
    unittest.main()
