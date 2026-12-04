"""Review item B: session continuity via documented identifiers only.

Group A (stdlib). Continuity must work with `x-claude-code-session-id`, and must
degrade to stateless call-id correlation when the client sends no header at all.
No custom client behaviour is ever required.
"""
from __future__ import annotations

import json
import random
import threading
import unittest

from .base import READ_TOOL, TOKEN, run_gateway, stop_gateway
from gateway.errors import GatewayError
from gateway.protocols.anthropic import transcript_context
from gateway.state import CallState, Store
from tests.harness import http


class SessionContinuity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw, cls.base = run_gateway("lab")

    @classmethod
    def tearDownClass(cls):
        stop_gateway(cls.gw)

    def _ask_read(self, headers=None):
        code, msg = http("POST", self.base + "/v1/messages", {
            "model": "lab-mock-claude", "max_tokens": 64, "tools": [READ_TOOL],
            "messages": [{"role": "user", "content": "read the file"}]}, headers=headers)
        self.assertEqual(code, 200)
        return [b for b in msg["content"] if b["type"] == "tool_use"][0]

    def test_documented_session_header_establishes_continuity(self):
        h = {"x-claude-code-session-id": "doc-session-1"}
        call = self._ask_read(h)
        code, msg = http("POST", self.base + "/v1/messages", {
            "model": "lab-mock-claude", "max_tokens": 64, "tools": [READ_TOOL],
            "messages": [{"role": "user", "content": "read the file"},
                         {"role": "assistant", "content": [{"type": "tool_use", "id": call["id"],
                                                            "name": call["name"], "input": call["input"]}]},
                         {"role": "user", "content": [
                             {"type": "tool_result", "tool_use_id": call["id"],
                              "content": json.dumps({"nonce": call["input"]["nonce"], "value": 5})}]}]},
            headers=h)
        self.assertEqual(code, 200)
        text = json.dumps(msg)
        self.assertIn("CC-04", text)
        self.assertIn(call["input"]["nonce"], text)

    def test_no_session_header_still_works(self):
        """4A-B: the default client (full history, no session id) must succeed."""
        call = self._ask_read()
        code, msg = http("POST", self.base + "/v1/messages", {
            "model": "lab-mock-claude", "max_tokens": 64, "tools": [READ_TOOL],
            "messages": [{"role": "user", "content": "read the file"},
                         {"role": "assistant", "content": [{"type": "tool_use", "id": call["id"],
                                                            "name": call["name"], "input": call["input"]}]},
                         {"role": "user", "content": [
                             {"type": "tool_result", "tool_use_id": call["id"],
                              "content": json.dumps({"nonce": call["input"]["nonce"], "value": 6})}]}]})
        self.assertEqual(code, 200)
        self.assertIn("CC-04", json.dumps(msg))

    def test_x_mock_scenario_header_has_no_effect(self):
        """4A-A: no gateway-specific escape hatch may alter real-client behaviour."""
        h = {"X-Mock-Scenario": "invalid_args"}
        call = self._ask_read(headers=h)
        self.assertEqual(call["name"], "Read")

    def test_full_conversation_replay_after_restart_of_turn_processing(self):
        """Re-sending an accepted history on later turns never fails (C: replay)."""
        call = self._ask_read()
        history = [{"role": "user", "content": "read the file"},
                   {"role": "assistant", "content": [{"type": "tool_use", "id": call["id"],
                                                      "name": call["name"], "input": call["input"]}]},
                   {"role": "user", "content": [
                       {"type": "tool_result", "tool_use_id": call["id"],
                        "content": json.dumps({"nonce": call["input"]["nonce"], "value": 7})}]}]
        for i in range(3):
            code, _ = http("POST", self.base + "/v1/messages", {
                "model": "lab-mock-claude", "max_tokens": 32,
                "messages": history + [{"role": "assistant", "content": [{"type": "text", "text": "ok"}]},
                                       {"role": "user", "content": f"continue {i}"}]})
            self.assertEqual(code, 200, f"replay #{i} must not fail")

    def test_session_cap_is_bounded(self):
        store = self.gw.store
        for i in range(600):
            store.get_session(f"cap-{i}", create=True)
        self.assertLessEqual(len(store._sessions), store._max_sessions)

    def test_duplicate_call_ids_are_rejected_per_turn(self):
        from gateway.errors import GatewayError
        s = self.gw.store.get_session("dup-test", create=True)
        t = self.gw.store.start_turn(s, "m")
        self.gw.store.register_call(t, "call_same", "Read", {}, awaiting=True)
        with self.assertRaises(GatewayError):
            self.gw.store.register_call(t, "call_same", "Read", {}, awaiting=True)

    def test_turn_expiry_purges_calls(self):
        s = self.gw.store.get_session("expiry-test", create=True)
        t = self.gw.store.start_turn(s, "m")
        self.gw.store.register_call(t, "call_exp", "Read", {}, awaiting=True)
        self.gw.store.finish_turn(t)
        t.finished -= 10_000          # simulate age
        self.gw.store.purge_expired()
        self.assertNotIn(t.turn_id, s.turns)

    def test_concurrent_result_submission_single_winner(self):
        """Two threads submitting the same payload: exactly one applies, the other replays."""
        s = self.gw.store.get_session("race", create=True)
        t = self.gw.store.start_turn(s, "m")
        self.gw.store.register_call(t, "call_race", "Read", {}, awaiting=True)
        results = []

        def go():
            call, replayed = self.gw.store.submit_result(s, "call_race", {"value": 1}, is_error=False)
            results.append(replayed)

        threads = [threading.Thread(target=go) for _ in range(8)]
        for th in threads:
            th.start()
        for th in threads:
            th.join()
        self.assertEqual(results.count(False), 1, "exactly one non-replayed acceptance")
        self.assertEqual(results.count(True), 7)


class ScopedContinuation(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.session = self.store.get_session(None, create=True)
        self.scope = ("client-a", "anthropic", "lab")
        self.prompt = [{"role": "user", "content": "read the file"}]
        self.arguments = {"file_path": "fixture.txt"}
        fingerprint, _ = transcript_context(self.prompt)
        turn = self.store.start_turn(self.session, "lab", client_scope=self.scope,
                                     transcript=fingerprint)
        self.store.register_call(turn, "call_a", "Read", self.arguments)

    def evidence(self, prompt=None, arguments=None):
        _, results = transcript_context([
            *(self.prompt if prompt is None else prompt),
            {"role": "assistant", "content": [
                {"type": "tool_use", "id": "call_a", "name": "Read",
                 "input": self.arguments if arguments is None else arguments}]},
            {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "call_a", "content": "fixture"}]},
        ])
        return results[0]

    def test_full_history_requires_matching_client_prefix_and_tool_arguments(self):
        for scope, evidence in (
            (self.scope, None),
            (self.scope, self.evidence(prompt=[{"role": "user", "content": "another conversation"}])),
            (self.scope, self.evidence(arguments={"file_path": "different.txt"})),
            (("client-b", "anthropic", "lab"), self.evidence()),
        ):
            with self.subTest(scope=scope, evidence=evidence):
                with self.assertRaises(GatewayError) as error:
                    self.store.submit_result(self.session, "call_a", {"value": 1}, False,
                                             client_scope=scope, evidence=evidence)
                self.assertEqual(error.exception.code, "unknown_call_id")
        _, replayed = self.store.submit_result(self.session, "call_a", {"value": 1}, False,
                                               client_scope=self.scope, evidence=self.evidence())
        self.assertFalse(replayed)
        _, replayed = self.store.submit_result(self.session, "call_a", {"value": 1}, False,
                                               client_scope=self.scope, evidence=self.evidence())
        self.assertTrue(replayed)
        with self.assertRaises(GatewayError) as error:
            self.store.submit_result(self.session, "call_a", {"value": 1}, True,
                                     client_scope=self.scope, evidence=self.evidence())
        self.assertEqual(error.exception.code, "conflicting_result")

    def test_explicit_session_is_not_searched_and_restart_does_not_adopt_old_calls(self):
        other = self.store.get_session("explicit", create=True)
        turn = self.store.start_turn(other, "lab", client_scope=self.scope)
        self.store.register_call(turn, "call_explicit", "Read", self.arguments)
        self.assertEqual(self.store.find_call(self.session, "call_explicit"), (None, None))
        restarted = Store()
        session = restarted.get_session(None, create=True)
        with self.assertRaises(GatewayError) as error:
            restarted.submit_result(session, "call_a", {"value": 1}, False,
                                    client_scope=self.scope, evidence=self.evidence())
        self.assertEqual(error.exception.code, "unknown_call_id")

    def test_concurrent_matching_call_ids_are_scoped_to_their_transcripts(self):
        from concurrent.futures import ThreadPoolExecutor

        other_prompt = [{"role": "user", "content": "read a different conversation"}]
        other_fingerprint, _ = transcript_context(other_prompt)
        other = self.store.start_turn(self.session, "lab", client_scope=self.scope,
                                      transcript=other_fingerprint)
        self.store.register_call(other, "call_a", "Read", self.arguments)

        def submit(value, evidence):
            return self.store.submit_result(
                self.session, "call_a", {"value": value}, False,
                client_scope=self.scope, evidence=evidence,
            )

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(submit, 1, self.evidence())
            second = executor.submit(submit, 2, self.evidence(prompt=other_prompt))
            first_call, first_replay = first.result(timeout=3)
            second_call, second_replay = second.result(timeout=3)
        self.assertEqual(first_call.result, {"value": 1})
        self.assertEqual(second_call.result, {"value": 2})
        self.assertFalse(first_replay or second_replay)


if __name__ == "__main__":
    unittest.main()
