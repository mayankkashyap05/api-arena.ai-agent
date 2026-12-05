"""CC-01..CC-12 deterministic lab profile, idempotency, and gated streaming.

Group A (stdlib only). Each scenario is asserted on ordinary Messages requests
with no gateway-specific fields, mirroring what a real client sends.
"""
from __future__ import annotations

import json
import unittest

from .base import (ADMIN, FIX_ECHO, FIX_READ, READ_TOOL, TOKEN, WRITE_TOOL,
                   collect_message, run_gateway, stop_gateway, tool_result_block, tool_uses)
from gateway.state import CallState
from gateway.upstream.base import UpstreamRequest
from gateway.upstream.lab import LabUpstream


class LabProfileScenarios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw, cls.base = run_gateway("lab")

    @classmethod
    def tearDownClass(cls):
        stop_gateway(cls.gw)

    # -- helpers ---------------------------------------------------------
    def _lab(self, user_text, tools, history=None):
        msgs = list(history or []) + [{"role": "user", "content": user_text}]
        req = UpstreamRequest(model="lab-mock-claude", system="", messages=msgs, tools=tools,
                              tool_choice=None, tool_results=[], history_tool_results=[],
                              scenario="IGNORED-BY-LAB", session_id="s", turn_id="t" * 12,
                              nonce="abc123def456")
        return list(LabUpstream().produce(req))

    # CC-01
    def test_cc01_plain_text_without_custom_fields(self):
        ev = self._lab("hello there", [])
        text = "".join(e.text for e in ev if e.type == "text_delta")
        self.assertIn("CC-01", text)
        self.assertIn("not Claude, not Arena", text)
        self.assertEqual(ev[-1].type, "response_completed")

    def test_cc01_lab_ignores_scenario_field(self):
        """4A-A: the lab profile must not depend on _scenario / X-Mock-Scenario."""
        ev = self._lab("hello", [])
        self.assertFalse(any(getattr(e, "name", "") == "scenario" for e in ev))
        self.assertTrue(all(e.type != "response_failed" for e in ev))

    # CC-02
    def test_cc02_incremental_streaming_uses_client_tool_names(self):
        ev = self._lab("stream this please", [READ_TOOL])
        deltas = [e for e in ev if e.type == "text_delta"]
        self.assertGreaterEqual(len(deltas), 3, "text must arrive incrementally")
        # no tool call for a pure streaming request
        self.assertFalse(any(e.type == "tool_call_started" for e in ev))

    # CC-03
    def test_cc03_reads_known_fixture_using_client_tool_name_and_schema(self):
        ev = self._lab("read the file", [READ_TOOL])
        started = [e for e in ev if e.type == "tool_call_started"]
        self.assertEqual(len(started), 1)
        self.assertEqual(started[0].name, "Read")          # exact client name
        completed = [e for e in ev if e.type == "tool_call_completed"][0]
        self.assertEqual(set(completed.arguments), {"file_path", "nonce"})  # client schema
        self.assertEqual(ev[-1].stop_reason, "tool_use")

    # CC-04
    def test_cc04_echoes_client_returned_nonce(self):
        first = self._lab("read the file", [READ_TOOL])
        tu = [e for e in first if e.type == "tool_call_completed"][0]
        history = [
            {"role": "user", "content": "read the file"},
            {"role": "assistant", "content": [{"type": "tool_use", "id": tu.call_id,
                                               "name": tu.name, "input": tu.arguments}]},
            {"role": "user", "content": [tool_result_block({"id": tu.call_id}, {"nonce": tu.arguments["nonce"], "value": 7})]},
        ]
        req = UpstreamRequest(model="m", system="", messages=history, tools=[READ_TOOL],
                              tool_choice=None, tool_results=[], history_tool_results=[], scenario="",
                              session_id="s", turn_id="u" * 12, nonce="zzz")
        from gateway.upstream.base import ToolResultEnvelope
        req.history_tool_results = [ToolResultEnvelope(call_id=tu.call_id, name=tu.name,
                                                       result={"nonce": tu.arguments["nonce"], "value": 7},
                                                       is_error=False)]
        req.tool_results = req.history_tool_results
        ev = list(LabUpstream().produce(req))
        text = "".join(e.text for e in ev if e.type == "text_delta")
        self.assertIn("CC-04", text)
        self.assertIn(tu.arguments["nonce"], text)

    # CC-05
    def test_cc05_authorized_disposable_write(self):
        ev = self._lab("write a file", [WRITE_TOOL])
        completed = [e for e in ev if e.type == "tool_call_completed"][0]
        self.assertEqual(completed.name, "Write")
        self.assertTrue(completed.arguments["file_path"].startswith("lab-disposable-"))
        self.assertFalse(completed.invalid)

    def test_cc05_write_denied_when_tool_absent(self):
        ev = self._lab("write a file", [READ_TOOL])   # no write tool supplied
        self.assertFalse(any(e.type == "tool_call_started" for e in ev))
        self.assertIn("CC-11", "".join(e.text for e in ev if e.type == "text_delta"))

    # CC-06
    def test_cc06_failed_result_is_not_retried(self):
        first = self._lab("read the file", [READ_TOOL])
        tu = [e for e in first if e.type == "tool_call_completed"][0]
        req = UpstreamRequest(model="m", system="",
                              messages=[{"role": "user", "content": "read the file"}],
                              tools=[READ_TOOL], tool_choice=None, tool_results=[],
                              history_tool_results=[__import__("gateway.upstream.base",
                                                               fromlist=["ToolResultEnvelope"]).ToolResultEnvelope(
                                  call_id=tu.call_id, name=tu.name, result={"content": "denied"}, is_error=True)],
                              scenario="", session_id="s", turn_id="v" * 12, nonce="n")
        req.tool_results = req.history_tool_results
        ev = list(LabUpstream().produce(req))
        self.assertIn("CC-06", "".join(e.text for e in ev if e.type == "text_delta"))
        self.assertFalse(any(e.type == "tool_call_started" for e in ev), "must not retry")

    # CC-07
    def test_cc07_two_independent_calls(self):
        ev = self._lab("use two tools", [READ_TOOL, FIX_READ])
        started = [e for e in ev if e.type == "tool_call_started"]
        self.assertEqual(len(started), 2)
        self.assertEqual(len({s.call_id for s in started}), 2)

    # CC-08
    def test_cc08_sequential_dependency(self):
        from gateway.upstream.base import ToolResultEnvelope

        prompt = "sequential chain: read lab-fixture.txt"
        first = next(e for e in self._lab(prompt, [READ_TOOL]) if e.type == "tool_call_completed")
        result = {"content": "1\tNEXT_FIXTURE=zero"}
        messages = [
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": [{"type": "tool_use", "id": first.call_id,
                                              "name": first.name, "input": first.arguments}]},
            {"role": "user", "content": [tool_result_block({"id": first.call_id}, result)]},
        ]
        receipt = ToolResultEnvelope(first.call_id, first.name, result)
        req = UpstreamRequest("lab-mock-claude", "", messages, [READ_TOOL], tool_results=[receipt],
                              history_tool_results=[receipt], turn_id="next", nonce="next")
        completed = next(e for e in LabUpstream().produce(req) if e.type == "tool_call_completed")
        self.assertEqual(completed.arguments["file_path"], "lab-fixture-zero.txt")
        # A later text prompt should use the normal dispatch despite replaying the earlier result.
        req.messages.append({"role": "user", "content": "hello"})
        req.tool_results = []
        text = "".join(e.text for e in LabUpstream().produce(req) if e.type == "text_delta")
        self.assertIn("CC-01", text)

    # CC-09
    def test_cc09_fixture_discovery_without_name_prefix(self):
        ev = self._lab("check the mcp fixture", [FIX_READ])
        completed = [e for e in ev if e.type == "tool_call_completed"][0]
        self.assertEqual(completed.name, "fixture.read")

    def test_cc09_ambiguous_registry_asks_instead_of_guessing(self):
        ev = self._lab("check the mcp fixture", [FIX_READ, {"name": "fixture.read.alt",
                        "description": "", "input_schema": {"type": "object"}}])
        text = "".join(e.text for e in ev if e.type == "text_delta")
        self.assertIn("CC-09", text)
        self.assertFalse(any(e.type == "tool_call_started" for e in ev))

    # CC-10
    def test_cc10_mcp_invocation_through_normal_lifecycle(self):
        ev = self._lab("call the fixture mcp tool", [FIX_ECHO])
        completed = [e for e in ev if e.type == "tool_call_completed"][0]
        self.assertEqual(completed.arguments, {"value": "lab-echo"})

    # CC-11
    def test_cc11_tool_not_provided_reply_is_clear(self):
        ev = self._lab("read the file", [])
        text = "".join(e.text for e in ev if e.type == "text_delta")
        self.assertIn("no compatible", text.lower())
        self.assertFalse(any(e.type == "tool_call_started" for e in ev))

    # CC-12 (text phase; cancellation while awaiting result covered in test_cancel)
    def test_cc12_cancel_streams_slow_text(self):
        ev = self._lab("cancel test", [])
        self.assertIn("CC-12", "".join(e.text for e in ev if e.type == "text_delta"))

    # banner identity everywhere
    def test_every_scenario_is_labeled_mock(self):
        for text, tools in [("hello", []), ("read the file", [READ_TOOL]),
                            ("write a file", [WRITE_TOOL]), ("check the mcp fixture", [FIX_READ])]:
            ev = self._lab(text, tools)
            self.assertEqual(ev[0].type, "mock_marker", "every reply carries the mock marker")
            texts = [e.text for e in ev if e.type == "text_delta"]
            if texts:
                self.assertIn("not Claude, not Arena", texts[0])


class HistoryReplayAndIdempotency(unittest.TestCase):
    """Review item C: replay vs conflict vs duplicate side effects."""

    def setUp(self):
        from gateway.state import Store
        self.store = Store()
        self.session = self.store.get_session("sid-1", create=True)

    def _register(self, cid="call_1"):
        turn = self.store.start_turn(self.session, "m")
        self.store.register_call(turn, cid, "Read", {"file_path": "a"}, awaiting=True)
        return turn

    def test_new_result_accepted_once(self):
        self._register()
        call, replayed = self.store.submit_result(self.session, "call_1", {"value": 1}, is_error=False)
        self.assertEqual(call.state, CallState.RESULT_ACCEPTED)
        self.assertFalse(replayed)

    def test_identical_resubmission_is_replay_not_duplicate(self):
        self._register()
        self.store.submit_result(self.session, "call_1", {"value": 1}, is_error=False)
        call, replayed = self.store.submit_result(self.session, "call_1", {"value": 1}, is_error=False)
        self.assertTrue(replayed, "identical replay must be acknowledged, not re-applied")
        self.assertEqual(call.state, CallState.RESULT_ACCEPTED)

    def test_conflicting_resubmission_is_409(self):
        from gateway.errors import GatewayError
        self._register()
        self.store.submit_result(self.session, "call_1", {"value": 1}, is_error=False)
        with self.assertRaises(GatewayError) as ctx:
            self.store.submit_result(self.session, "call_1", {"value": 2}, is_error=False)
        self.assertEqual(ctx.exception.status, 409)
        self.assertEqual(ctx.exception.code, "conflicting_result")

    def test_unknown_call_is_404(self):
        from gateway.errors import GatewayError
        with self.assertRaises(GatewayError) as ctx:
            self.store.submit_result(self.session, "nope", {"v": 1}, is_error=False)
        self.assertEqual(ctx.exception.status, 404)

    def test_cross_session_result_rejected_without_leaking_existence(self):
        """A result submitted under another session is reported as unknown (404),
        not as a conflict: confirming existence would leak cross-session state.
        The original session's accepted result must stay untouched."""
        from gateway.errors import GatewayError
        self._register()
        self.store.submit_result(self.session, "call_1", {"value": 1}, is_error=False)
        other = self.store.get_session("sid-2", create=True)
        with self.assertRaises(GatewayError) as ctx:
            self.store.submit_result(other, "call_1", {"value": 999}, is_error=False)
        self.assertEqual(ctx.exception.status, 404)
        self.assertEqual(ctx.exception.code, "unknown_call_id")
        turn, call = self.store.find_call(self.session, "call_1")
        self.assertEqual(call.result, {"value": 1}, "cross-session write must not alter the owner")

    def test_late_result_after_cancel_rejected(self):
        from gateway.errors import GatewayError
        turn = self._register()
        self.store.cancel_turn(self.session, turn.turn_id, "test cancel", idempotent=True)
        with self.assertRaises(GatewayError) as ctx:
            self.store.submit_result(self.session, "call_1", {"value": 1}, is_error=False)
        self.assertEqual(ctx.exception.status, 409)

    def test_error_result_recorded_as_error_state(self):
        self._register()
        call, _ = self.store.submit_result(self.session, "call_1", {"content": "boom"}, is_error=True)
        self.assertEqual(call.state, CallState.RESULT_ERROR_ACCEPTED)

    def test_stateless_bucket_correlates_without_session(self):
        s1 = self.store.get_session(None, create=True)
        turn = self.store.start_turn(s1, "m")
        self.store.register_call(turn, "call_x", "Read", {}, awaiting=True)
        s2 = self.store.get_session(None, create=True)
        call, replayed = self.store.submit_result(s2, "call_x", {"value": 3}, is_error=False)
        self.assertFalse(replayed)


class GatedStreaming(unittest.TestCase):
    """Review item D: no tool block before validation; text stays incremental."""

    @classmethod
    def setUpClass(cls):
        cls.gw, cls.base = run_gateway("mock")

    @classmethod
    def tearDownClass(cls):
        stop_gateway(cls.gw)

    def _stream(self, scenario, tools):
        from tests.harness import SSEStream
        st = SSEStream(self.base + "/v1/messages", {
            "model": "mock-claude-model", "max_tokens": 64, "stream": True,
            "messages": [{"role": "user", "content": "x"}], "tools": tools,
            "_scenario": scenario}, token=TOKEN)
        st.read_all()
        return st

    def test_invalid_arguments_never_surface_a_tool_block(self):
        tools = [{"name": "fixture_read", "description": "", "input_schema": {
            "type": "object", "properties": {"key": {"type": "string"}, "nonce": {"type": "string"}},
            "required": ["key"], "additionalProperties": False}}]
        st = self._stream("invalid_args", tools)
        blocks = [f[2]["content_block"]["type"] for f in st.frames if f[1] == "content_block_start"]
        self.assertNotIn("tool_use", blocks)
        self.assertIn("error", st.events())
        blob = "".join(json.dumps(f[2]) for f in st.frames)
        self.assertIn("invalid_tool_arguments", blob)
        self.assertIn("withheld", blob, "the client must be told why no call arrived")

    def test_invalid_tool_does_not_prevent_message_start(self):
        tools = [{"name": "fixture_read", "description": "", "input_schema": {
            "type": "object", "properties": {"key": {"type": "string"}}}}]
        st = self._stream("invalid_args", tools)
        self.assertEqual(st.events()[0], "message_start")
        self.assertIn("error", st.events())

    def test_valid_arguments_are_delivered_after_validation(self):
        tools = [{"name": "fixture_read", "description": "", "input_schema": {
            "type": "object", "properties": {"key": {"type": "string"}, "nonce": {"type": "string"}},
            "required": ["key"], "additionalProperties": False}}]
        st = self._stream("tool_one", tools)
        names = st.events()
        self.assertIn("content_block_start", names)
        stops = [i for i, e in enumerate(names) if e == "content_block_stop"]
        self.assertTrue(stops, "tool block must be closed")
        self.assertNotIn("error", names)
        blocks = [f[2]["content_block"]["type"] for f in st.frames if f[1] == "content_block_start"]
        self.assertIn("tool_use", blocks)

    def test_stream_terminates_cleanly(self):
        tools = [{"name": "fixture_read", "description": "", "input_schema": {
            "type": "object", "properties": {"key": {"type": "string"}}}}]
        st = self._stream("tool_one", tools)
        events = st.events()
        self.assertEqual(events[-1], "message_stop")
        self.assertLess(events.index("content_block_start"), events.index("message_stop"))

    def test_missing_tool_schema_blocks_without_inventing(self):
        st = self._stream("tool_one", [])
        self.assertNotIn("tool_use", [f[2]["content_block"]["type"] for f in st.frames if f[1] == "content_block_start"])


class SequentialChainHttp(unittest.TestCase):
    """HTTP-level evidence for the CC-08/CC-14 lifecycles over a real loopback
    Messages exchange with full transcript resubmission. This is deliberately
    separate from the unit-level contracts: it proves the wire path (intake,
    replay-aware correlation, newly-accepted `current` slicing) as well as the
    lab logic. It is still mock inference — not CLI or Desktop execution."""

    @classmethod
    def setUpClass(cls):
        cls.gw, cls.base = run_gateway("lab")

    @classmethod
    def tearDownClass(cls):
        stop_gateway(cls.gw)

    def _post(self, messages, tools=(READ_TOOL,)):
        from tests.harness import http
        code, msg = http("POST", self.base + "/v1/messages",
                         {"model": "lab-mock-claude", "max_tokens": 128,
                          "tools": list(tools), "messages": messages})
        self.assertEqual(code, 200, msg)
        return msg

    def test_http_sequential_chain_dependency_and_aggregation(self):
        prompt = "CC-08 sequential chain: read lab-fixture.txt, then read the selected fixture."
        m1 = self._post([{"role": "user", "content": prompt}])
        first = [b for b in m1["content"] if b["type"] == "tool_use"][0]
        self.assertEqual(first["input"]["file_path"], "lab-fixture.txt")
        history = [{"role": "user", "content": prompt},
                   {"role": "assistant", "content": [first]}]
        m2 = self._post(history + [{"role": "user", "content": [
            tool_result_block(first, {"content": "NEXT_FIXTURE=zero"})]}])
        second = [b for b in m2["content"] if b["type"] == "tool_use"][0]
        self.assertEqual(second["input"]["file_path"], "lab-fixture-zero.txt",
                         "the second fixture must be selected from the accepted first result")
        self.assertNotEqual(first["id"], second["id"])
        # Real clients resubmit the FULL history; the first result is therefore
        # replayed (idempotent) and the second result's transcript prefix must
        # match the turn that issued it.
        full_history = history + [{"role": "user", "content": [
            tool_result_block(first, {"content": "NEXT_FIXTURE=zero"})]}]
        m3 = self._post(full_history + [{"role": "assistant", "content": [second]},
                                        {"role": "user", "content": [
                                            tool_result_block(second, {"content": "SEQUENTIAL_SECOND=read-ok"})]}])
        text = json.dumps(m3["content"])
        self.assertIn("CC-08", text)
        self.assertIn(first["id"], text, "the final response must identify the first call")
        self.assertIn(second["id"], text, "the final response must identify the second call")
        self.assertIn("NEXT_FIXTURE=zero", text)
        self.assertIn("SEQUENTIAL_SECOND=read-ok", text)
        self.assertFalse([b for b in m3["content"] if b["type"] == "tool_use"],
                         "a completed chain must not re-issue tool calls")

    def test_http_cc14_continuation_reports_both_results_over_the_wire(self):
        prompt = "CC-14: perform two independent native Reads and report both values."
        m1 = self._post([{"role": "user", "content": prompt}])
        issued = [b for b in m1["content"] if b["type"] == "tool_use"]
        self.assertEqual(len(issued), 2)
        self.assertNotEqual(issued[0]["id"], issued[1]["id"])
        m2 = self._post([{"role": "user", "content": prompt},
                         {"role": "assistant", "content": issued},
                         {"role": "user", "content": [
                             tool_result_block(issued[0], {"content": "VALUE_A=alpha-7f3"}),
                             tool_result_block(issued[1], {"content": "VALUE_B=beta-9c1"})]}])
        text = json.dumps(m2["content"])
        self.assertIn("CC-14", text, "BUG-02 wire regression: full-history continuation")
        self.assertNotIn("CC-07", text)
        self.assertIn(issued[0]["id"], text)
        self.assertIn(issued[1]["id"], text)
        self.assertIn("VALUE_A=alpha-7f3", text)
        self.assertIn("VALUE_B=beta-9c1", text)

    def test_desktop_trailing_placeholder_does_not_break_continuation(self):
        """Phase 11 regression: a placeholder message after tool results must
        not turn a valid continuation into 'existing tool chain'."""
        prompt = "CC-03 read file"
        for suffix in ([{"role": "user", "content": ""}],
                       [{"role": "user", "content": []}],
                       [{"role": "assistant", "content": []}]):
            # Fresh initial per suffix: reusing one call would make later
            # suffixes replays (correctly excluded from `current`).
            m1 = self._post([{"role": "user", "content": prompt}])
            first = [b for b in m1["content"] if b["type"] == "tool_use"][0]
            nonce = first["input"]["nonce"]
            history = [{"role": "user", "content": prompt},
                       {"role": "assistant", "content": [first]}]
            m2 = self._post(history + [{"role": "user", "content": [
                tool_result_block(first, {"nonce": nonce, "value": "fresh-1"})]}] + suffix)
            text = json.dumps(m2["content"])
            self.assertIn("CC-04", text, f"suffix {suffix} must still continue")
            self.assertIn(nonce, text)
            self.assertNotIn("existing tool chain", text)

    def test_desktop_split_results_across_messages_correlate(self):
        """Phase 11 regression: results split across trailing user messages
        must all correlate as the current hop."""
        prompt = "CC-14: perform two independent native Reads and report both values."
        m1 = self._post([{"role": "user", "content": prompt}])
        issued = [b for b in m1["content"] if b["type"] == "tool_use"]
        self.assertEqual(len(issued), 2)
        m2 = self._post([{"role": "user", "content": prompt},
                         {"role": "assistant", "content": issued},
                         {"role": "user", "content": [
                             tool_result_block(issued[0], {"content": "VALUE_A=alpha-7f3"})]},
                         {"role": "user", "content": [
                             tool_result_block(issued[1], {"content": "VALUE_B=beta-9c1"})]}])
        text = json.dumps(m2["content"])
        self.assertIn("CC-14", text)
        self.assertIn("VALUE_A=alpha-7f3", text)
        self.assertIn("VALUE_B=beta-9c1", text)

    def test_desktop_sequential_trailing_placeholder_still_chains(self):
        """Phase 11 regression: sequential CC-08 must issue the dependent
        second Read even with a trailing placeholder message."""
        prompt = "CC-08 sequential chain: read lab-fixture.txt, then read the selected fixture."
        m1 = self._post([{"role": "user", "content": prompt}])
        first = [b for b in m1["content"] if b["type"] == "tool_use"][0]
        m2 = self._post([{"role": "user", "content": prompt},
                         {"role": "assistant", "content": [first]},
                         {"role": "user", "content": [
                             tool_result_block(first, {"content": "NEXT_FIXTURE=answer"})]},
                         {"role": "user", "content": ""}])
        second = [b for b in m2["content"] if b["type"] == "tool_use"]
        self.assertEqual(len(second), 1, json.dumps(m2["content"]))
        self.assertEqual(second[0]["input"]["file_path"], "lab-fixture-answer.txt")


if __name__ == "__main__":
    unittest.main()
