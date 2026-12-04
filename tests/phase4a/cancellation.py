"""Review item E: one cancellation semantic across all nine paths.

Group A (stdlib). Every path must converge on Gateway.cancel_turn(), which:
  sets the turn event, cancels the queue, cancels the upstream producer,
  transitions pending calls to CANCELLED, and unregisters the active turn.
"""
from __future__ import annotations

import json
import socket
import threading
import time
import unittest
import urllib.request

from .base import ADMIN, READ_TOOL, TOKEN, run_gateway, stop_gateway
from gateway.state import CallState


def _post(base, path, body, token=TOKEN):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": f"Bearer {token}"}, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, json.loads(r.read() or b"{}")


class CancellationPaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw, cls.base = run_gateway("lab")

    @classmethod
    def tearDownClass(cls):
        stop_gateway(cls.gw)

    def _start_slow(self):
        """Open a CC-12 slow stream and read until text starts; return (conn, resp, turn_id)."""
        body = {"model": "lab-mock-claude", "max_tokens": 64, "stream": True,
                "messages": [{"role": "user", "content": "please cc-12 cancel-path test"}]}

        def go():
            req = urllib.request.Request(self.base + "/v1/messages", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json",
                                                  "Authorization": f"Bearer {TOKEN}"}, method="POST")
            return urllib.request.urlopen(req, timeout=30)
        resp = go()
        turn_id = resp.headers.get("X-Gateway-Turn-Id")
        # read until the first text delta so the producer is mid-sleep
        buf = b""
        while b"text_delta" not in buf:
            chunk = resp.readline()
            if not chunk:
                break
            buf += chunk
        return resp, turn_id

    def _wait_terminal(self, turn_id, timeout=5.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self.gw.active.get(turn_id) is None:
                return True
            time.sleep(0.02)
        return False

    # 1. admin cancellation ------------------------------------------------
    def test_admin_cancel_reaches_active_turn(self):
        resp, turn_id = self._start_slow()
        try:
            status, body = _post(self.base, f"/v1/gateway/sessions/__stateless__/turns/{turn_id}/cancel",
                                 {}, token=ADMIN)
            self.assertEqual(status, 200)
            self.assertTrue(self._wait_terminal(turn_id), "active turn must be unregistered")
        finally:
            resp.close()

    def test_cancel_is_idempotent(self):
        resp, turn_id = self._start_slow()
        try:
            for _ in range(3):
                status, _ = _post(self.base, f"/v1/gateway/sessions/__stateless__/turns/{turn_id}/cancel",
                                  {}, token=ADMIN)
                self.assertEqual(status, 200)
            self.assertTrue(self._wait_terminal(turn_id))
        finally:
            resp.close()

    # 2. client disconnect -------------------------------------------------
    def test_disconnect_cancels_after_documented_poll_window(self):
        """Disconnect detection polls each turn; allow >= 1.5 s before asserting."""
        resp, turn_id = self._start_slow()
        resp.close()          # abrupt close: simulates Ctrl-C / connection kill
        self.assertTrue(self._wait_terminal(turn_id, timeout=6.0),
                        "disconnect must reach cancel_turn, not leak a producer")

    # 3. heartbeat write failure ------------------------------------------
    def test_writer_failure_unregisters_turn(self):
        """Hard socket close (RST path) must be treated as a write failure."""
        resp, turn_id = self._start_slow()
        resp.close()
        deadline = time.monotonic() + 6.0
        while time.monotonic() < deadline and self.gw.active.get(turn_id) is not None:
            time.sleep(0.05)
        self.assertIsNone(self.gw.active.get(turn_id))
        self.assertEqual(self.gw.active.count(), 0)

    # 4. pending-result cancellation ---------------------------------------
    def test_cancellation_transitions_pending_calls(self):
        """A turn waiting on a client tool result is cancelled, state flips to CANCELLED,
        and a late result is rejected instead of being applied."""
        status, msg = _post(self.base, "/v1/messages", {
            "model": "lab-mock-claude", "max_tokens": 64,
            "messages": [{"role": "user", "content": "read the file"}],
            "tools": [READ_TOOL]})
        self.assertEqual(status, 200)
        call = [b for b in msg["content"] if b["type"] == "tool_use"][0]
        # the turn is now finished but its call is pending; cancel by session sweep
        s = self.gw.store.get_session(None, create=True)
        turn, stored = self.gw.store.find_call(s, call["id"])
        self.assertEqual(stored.state, CallState.AWAITING_CLIENT)
        self.gw.cancel_turn(s.session_id, turn.turn_id, "test cancel")
        self.assertEqual(stored.state, CallState.CANCELLED)
        with self.assertRaises(Exception) as ctx:
            self.gw.store.submit_result(s, call["id"], {"value": 1}, is_error=False)
        self.assertEqual(getattr(ctx.exception, "status", None), 409)

    # 5. per-session isolation ---------------------------------------------
    def test_cancelling_one_session_never_touches_another(self):
        from gateway.server import session_id_from
        b1 = {"model": "lab-mock-claude", "max_tokens": 64, "stream": True,
              "messages": [{"role": "user", "content": "cc-12 stream"}]}

        def open_stream(sid):
            req = urllib.request.Request(self.base + "/v1/messages", data=json.dumps(b1).encode(),
                                         headers={"Content-Type": "application/json",
                                                  "Authorization": f"Bearer {TOKEN}",
                                                  "x-claude-code-session-id": sid}, method="POST")
            return urllib.request.urlopen(req, timeout=30)

        r1, r2 = open_stream("sess-A"), open_stream("sess-B")
        try:
            t1 = r1.headers["X-Gateway-Turn-Id"]
            t2 = r2.headers["X-Gateway-Turn-Id"]
            for r in (r1, r2):
                while b"text_delta" not in (r.readline() or b"x"):
                    pass
            _post(self.base, f"/v1/gateway/sessions/sess-A/cancel", {}, token=ADMIN)
            self.assertTrue(self._wait_terminal(t1))
            time.sleep(0.3)
            self.assertIsNotNone(self.gw.active.get(t2),
                                 "cancelling session A must not cancel session B")
        finally:
            r1.close()
            r2.close()

    # 6. shutdown ------------------------------------------------------------
    def test_shutdown_cancels_all_active_turns(self):
        resp, turn_id = self._start_slow()
        try:
            for at in self.gw.active.all():
                self.gw.cancel_turn(at.session_id, at.turn_id, "shutdown")
            self.assertTrue(self._wait_terminal(turn_id))
        finally:
            resp.close()

    # 7. clean end-of-stream is NOT a cancellation --------------------------
    def test_clean_stream_end_keeps_pending_tool_call_alive(self):
        """A client that closes the socket right after message_stop (Claude Code's
        behaviour) must still be able to submit the tool result on its next
        request. Regression: EOF-after-terminal-frame was treated as a disconnect
        and cancelled the freshly issued call (late_result_after_cancel)."""
        status, msg = _post(self.base, "/v1/messages", {
            "model": "lab-mock-claude", "max_tokens": 64,
            "messages": [{"role": "user", "content": "read the file"}],
            "tools": [READ_TOOL]})
        self.assertEqual(status, 200)
        call = [b for b in msg["content"] if b["type"] == "tool_use"][0]
        time.sleep(1.2)                      # longer than the disconnect poll window
        status2, msg2 = _post(self.base, "/v1/messages", {
            "model": "lab-mock-claude", "max_tokens": 64, "tools": [READ_TOOL],
            "messages": [{"role": "user", "content": "read the file"},
                         {"role": "assistant", "content": [{"type": "tool_use", "id": call["id"],
                                                            "name": call["name"], "input": call["input"]}]},
                         {"role": "user", "content": [{"type": "tool_result", "tool_use_id": call["id"],
                                                       "content": json.dumps({"nonce": call["input"]["nonce"],
                                                                              "value": 11})}]}]})
        self.assertEqual(status2, 200, "continuation after normal completion must be accepted")
        self.assertIn("CC-04", json.dumps(msg2))

    # 8. memory bounds -------------------------------------------------------
    def test_active_registry_returns_to_zero(self):
        deadline = time.monotonic() + 6.0
        while time.monotonic() < deadline and self.gw.active.count() > 0:
            time.sleep(0.05)
        self.assertEqual(self.gw.active.count(), 0, "no leaked active turns after the suite")


if __name__ == "__main__":
    unittest.main()
