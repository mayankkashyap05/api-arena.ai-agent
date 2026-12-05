"""Network-free regressions for native tool and MCP continuation contracts."""
from __future__ import annotations

import json
import tempfile
import unittest
from itertools import permutations

from gateway.errors import GatewayError
from gateway.state import CallState, Store
from gateway.upstream.base import ToolResultEnvelope, UpstreamRequest
from gateway.upstream.lab import LabUpstream, MULTI_READ_PATHS
from gateway.tracing import SanitizedTracer, result_digest


FIXTURE_TOOL = {
    "name": "mcp__phase4c-fixture__fixture_value",
    "description": "Return a deterministic fixture value for a key. Test only.",
    "input_schema": {
        "type": "object",
        "properties": {"key": {"type": "string", "enum": ["answer", "zero"]}},
        "required": ["key"],
        "additionalProperties": False,
    },
}
READ_TOOL = {
    "name": "Read",
    "description": "Read a local file.",
    "input_schema": {
        "type": "object",
        "properties": {"file_path": {"type": "string"}, "nonce": {"type": "string"}},
        "required": ["file_path"],
    },
}
WRITE_TOOL = {
    "name": "Write",
    "description": "Write a file.",
    "input_schema": {
        "type": "object",
        "properties": {"file_path": {"type": "string"}, "content": {"type": "string"},
                       "nonce": {"type": "string"}},
        "required": ["file_path", "content"],
    },
}
EDIT_TOOL = {
    "name": "Edit",
    "description": "Edit a file by replacing an exact string.",
    "input_schema": {
        "type": "object",
        "properties": {"file_path": {"type": "string"}, "old_string": {"type": "string"},
                       "new_string": {"type": "string"}},
        "required": ["file_path", "old_string", "new_string"],
    },
}
MULTI_EDIT_TOOL = {
    "name": "MultiEdit",
    "description": "Apply several exact replacements.",
    "input_schema": {
        "type": "object",
        "properties": {"file_path": {"type": "string"},
                       "edits": {"type": "array", "items": {"type": "object"}}},
        "required": ["file_path", "edits"],
    },
}


def request(text, tools, *, tool_results=None, history=None, messages=None, nonce="abc123def456"):
    return UpstreamRequest(
        model="mock-claude-model", system="", messages=messages or [{"role": "user", "content": text}],
        tools=tools, tool_results=list(tool_results or []), history_tool_results=list(history or []),
        session_id="fixture-session", turn_id="fixture-turn", nonce=nonce,
    )


def texts(events):
    return "".join(event.text for event in events if event.type == "text_delta")


def calls(events):
    return [event for event in events if event.type == "tool_call_completed"]


class McpContinuationContracts(unittest.TestCase):
    def test_cc13_emits_native_edit_using_supplied_schema(self):
        edit_tool = {"name": "Edit", "input_schema": {"type": "object", "properties": {
            "file_path": {"type": "string"}, "old_string": {"type": "string"},
            "new_string": {"type": "string"}}, "required": ["file_path", "old_string", "new_string"]}}
        emitted = calls(list(LabUpstream().produce(request(
            "CC-13: Use native Edit to replace EDIT_BEFORE with EDIT_AFTER in lab-edit-fixture.txt.",
            [edit_tool],
        ))))
        self.assertEqual(len(emitted), 1)
        self.assertEqual(emitted[0].name, "Edit")
        self.assertEqual(emitted[0].arguments, {"file_path": "lab-edit-fixture.txt",
                                                 "old_string": "EDIT_BEFORE",
                                                 "new_string": "EDIT_AFTER"})

    def test_cc14_emits_two_independent_reads_with_unique_ids(self):
        emitted = calls(list(LabUpstream().produce(request(
            "CC-14: perform two independent native Reads of the fixtures and report both.", [READ_TOOL],
        ))))
        self.assertEqual(len(emitted), 2)
        self.assertEqual([call.arguments["file_path"] for call in emitted],
                         ["lab-multi-read-a.txt", "lab-multi-read-b.txt"])
        self.assertNotEqual(emitted[0].call_id, emitted[1].call_id)

    def test_optional_trace_is_disabled_by_default(self):
        tracer = SanitizedTracer(None)
        tracer.record("request_started", request_id="r1", model="mock-claude-model")
        self.assertFalse(tracer.enabled)

    def test_trace_only_persists_allowlisted_metadata_and_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = f"{directory}/trace.jsonl"
            tracer = SanitizedTracer(path, salt=b"phase4c-test-salt")
            session = "private-session-id"
            session_hash = tracer.session_hash(session)
            tracer.record(
                "tool_result_accepted", request_id="r123", session_hash=session_hash,
                tool_name=FIXTURE_TOOL["name"], tool_call_id="call_1", model="mock-claude-model",
                result_accepted=True, result_is_error=False, result_hash=result_digest({"value": 42}, False),
                replayed=False, message_body="private conversation", token="secret",
                tool_arguments={"key": "private"},
            )
            with open(path, encoding="utf-8") as stream:
                line = stream.read()
            event = json.loads(line)
            self.assertEqual(event["session_hash"], session_hash)
            self.assertNotIn(session, line)
            self.assertNotIn("private conversation", line)
            self.assertNotIn("secret", line)
            self.assertNotIn("tool_arguments", line)
            self.assertEqual(event["tool_call_id"], "call_1")
            self.assertEqual(event["result_hash"], result_digest({"value": 42}, False))

    def test_cc09_actual_schema_emits_mcp_tool_request_not_cc01(self):
        events = list(LabUpstream().produce(request(
            "CC-09: Call the project MCP fixture_value tool with key answer and report the result.",
            [FIXTURE_TOOL],
        )))
        emitted = calls(events)
        self.assertEqual(len(emitted), 1)
        self.assertEqual(emitted[0].name, FIXTURE_TOOL["name"])
        self.assertEqual(emitted[0].arguments, {"key": "answer"})
        self.assertEqual(events[-1].stop_reason, "tool_use")
        self.assertNotIn("CC-01", texts(events))

    def test_mcp_success_result_returns_cc10_with_value(self):
        call_id = "call_lab_fixture_0"
        result = {"content": '{"key":"answer","value":42}'}
        receipt = ToolResultEnvelope(call_id, FIXTURE_TOOL["name"], result, False)
        events = list(LabUpstream().produce(request(
            "CC-09: Call the project MCP fixture_value tool with key answer and report the result.",
            [FIXTURE_TOOL], tool_results=[receipt], history=[receipt],
        )))
        self.assertIn("CC-10", texts(events))
        self.assertIn("42", texts(events))
        self.assertFalse(calls(events))

    def test_mcp_denied_result_returns_cc06_without_retry(self):
        self._assert_client_error_continuation("denied by user")

    def test_mcp_blocked_result_returns_cc06_without_success_claim(self):
        self._assert_client_error_continuation("blocked by client policy")

    def test_mcp_execution_error_returns_cc06_without_retry(self):
        self._assert_client_error_continuation("fixture process returned an error")

    def _assert_client_error_continuation(self, error_text):
        call_id = "call_lab_fixture_error_0"
        receipt = ToolResultEnvelope(call_id, FIXTURE_TOOL["name"], {"content": error_text}, True)
        events = list(LabUpstream().produce(request(
            "CC-09: Call the project MCP fixture_value tool with key answer and report the result.",
            [FIXTURE_TOOL], tool_results=[receipt], history=[receipt],
        )))
        self.assertIn("CC-06", texts(events))
        self.assertIn(call_id, texts(events))
        self.assertNotIn("CC-10", texts(events))
        self.assertFalse(calls(events), "an error result must not trigger an automatic retry")

    def test_historical_mcp_result_replay_is_idempotent_and_not_reexecuted(self):
        store = Store()
        session = store.get_session("mcp-session", create=True)
        turn = store.start_turn(session, "mock-claude-model")
        store.register_call(turn, "call_old", FIXTURE_TOOL["name"], {"key": "answer"}, awaiting=True)
        payload = {"key": "answer", "value": 42}
        _, replayed_first = store.submit_result(session, "call_old", payload, False)
        _, replayed_second = store.submit_result(session, "call_old", payload, False)
        self.assertFalse(replayed_first)
        self.assertTrue(replayed_second)
        self.assertEqual(store.find_call(session, "call_old")[1].state, CallState.RESULT_ACCEPTED)

        old_result = ToolResultEnvelope("call_old", FIXTURE_TOOL["name"], payload, False)
        events = list(LabUpstream().produce(request(
            "hello", [FIXTURE_TOOL], tool_results=[], history=[old_result],
        )))
        self.assertIn("CC-01", texts(events))
        self.assertFalse(calls(events))

    def test_unknown_mcp_call_id_is_rejected(self):
        store = Store()
        session = store.get_session("mcp-session", create=True)
        with self.assertRaises(GatewayError) as ctx:
            store.submit_result(session, "call_missing", {"value": 42}, False)
        self.assertEqual(ctx.exception.status, 404)
        self.assertEqual(ctx.exception.code, "unknown_call_id")

    def test_cancelled_mcp_call_rejects_late_result(self):
        store = Store()
        session = store.get_session("mcp-session", create=True)
        turn = store.start_turn(session, "mock-claude-model")
        store.register_call(turn, "call_cancelled", FIXTURE_TOOL["name"], {"key": "answer"}, awaiting=True)
        store.cancel_turn(session, turn.turn_id, "client cancelled", idempotent=True)
        with self.assertRaises(GatewayError) as ctx:
            store.submit_result(session, "call_cancelled", {"value": 42}, False)
        self.assertEqual(ctx.exception.code, "late_result_after_cancel")

    def test_cc08_second_read_waits_for_first_result_and_final_includes_both(self):
        profile = LabUpstream()
        prompt = "CC-08 sequential chain: read lab-fixture.txt, then read the selected fixture."
        first_req = request(prompt, [READ_TOOL], nonce="firstnonce")
        first_events = list(profile.produce(first_req))
        first = calls(first_events)[0]
        self.assertEqual(first.arguments["file_path"], "lab-fixture.txt")

        first_payload = {"content": "NEXT_FIXTURE=zero"}
        first_receipt = ToolResultEnvelope(first.call_id, first.name, first_payload, False)
        first_messages = [
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": [{"type": "tool_use", "id": first.call_id,
                                                   "name": first.name, "input": first.arguments}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": first.call_id,
                                              "content": "NEXT_FIXTURE=zero"}]},
        ]
        second_events = list(profile.produce(request(
            prompt, [READ_TOOL], tool_results=[first_receipt], history=[first_receipt],
            messages=first_messages, nonce="secondnonce",
        )))
        second = calls(second_events)[0]
        self.assertEqual(second.arguments["file_path"], "lab-fixture-zero.txt")
        self.assertNotEqual(first.call_id, second.call_id)

        second_payload = {"content": "SEQUENTIAL_SECOND=read-ok"}
        second_receipt = ToolResultEnvelope(second.call_id, second.name, second_payload, False)
        complete_messages = first_messages + [
            {"role": "assistant", "content": [{"type": "tool_use", "id": second.call_id,
                                                   "name": second.name, "input": second.arguments}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": second.call_id,
                                              "content": "SEQUENTIAL_SECOND=read-ok"}]},
        ]
        final_events = list(profile.produce(request(
            prompt, [READ_TOOL], tool_results=[second_receipt], history=[first_receipt, second_receipt],
            messages=complete_messages, nonce="finalnonce",
        )))
        final = texts(final_events)
        self.assertIn("CC-08", final)
        self.assertIn(first.call_id, final)
        self.assertIn(second.call_id, final)
        self.assertIn("NEXT_FIXTURE=zero", final)
        self.assertIn("SEQUENTIAL_SECOND=read-ok", final)
        self.assertFalse(calls(final_events))


class ToolSelectionContracts(unittest.TestCase):
    """BUG-01: registry ordering must never change operation semantics.

    CC-05 requests the client's native Write tool; CC-13 requests the native
    Edit tool. A missing intended tool is an explicit unavailability, never a
    substituted operation.
    """

    def test_cc05_selects_write_for_every_registry_permutation(self):
        for order in permutations([WRITE_TOOL, EDIT_TOOL, MULTI_EDIT_TOOL]):
            with self.subTest(order=[t["name"] for t in order]):
                emitted = calls(list(LabUpstream().produce(request(
                    "CC-05: create lab-disposable-write.txt in the disposable workspace.", list(order),
                ))))
                self.assertEqual(len(emitted), 1)
                self.assertEqual(emitted[0].name, "Write",
                                 "CC-05 must request Write regardless of registry order")
                self.assertIn("content", emitted[0].arguments)
                self.assertNotIn("old_string", emitted[0].arguments)

    def test_cc13_selects_edit_for_every_registry_permutation(self):
        for order in permutations([WRITE_TOOL, EDIT_TOOL]):
            with self.subTest(order=[t["name"] for t in order]):
                emitted = calls(list(LabUpstream().produce(request(
                    "CC-13: replace EDIT_BEFORE with EDIT_AFTER in lab-edit-fixture.txt.", list(order),
                ))))
                self.assertEqual(len(emitted), 1)
                self.assertEqual(emitted[0].name, "Edit",
                                 "CC-13 must request Edit regardless of registry order")
                self.assertEqual(emitted[0].arguments["old_string"], "EDIT_BEFORE")
                self.assertEqual(emitted[0].arguments["new_string"], "EDIT_AFTER")

    def test_cc05_reports_unavailable_when_only_edit_tools_supplied(self):
        events = list(LabUpstream().produce(request(
            "CC-05: create lab-disposable-write.txt.", [EDIT_TOOL, MULTI_EDIT_TOOL])))
        self.assertFalse(calls(events), "an Edit tool must never substitute for Write")
        self.assertIn("CC-11", texts(events))

    def test_cc13_reports_unavailable_when_only_write_tools_supplied(self):
        events = list(LabUpstream().produce(request(
            "CC-13: replace EDIT_BEFORE with EDIT_AFTER.", [WRITE_TOOL])))
        self.assertFalse(calls(events), "a Write tool must never substitute for Edit")
        self.assertIn("CC-11", texts(events))

    def test_cc05_write_arguments_stay_inside_disposable_fixture_set(self):
        emitted = calls(list(LabUpstream().produce(request(
            "CC-05: create lab-disposable-write.txt.", [EDIT_TOOL, WRITE_TOOL]))))
        self.assertEqual(emitted[0].arguments["file_path"], "lab-disposable-write.txt")


class ContinuationCorrelationContracts(unittest.TestCase):
    """BUG-02: continuations correlate with the actual current tool calls.

    A full-history Anthropic continuation ends with a tool-result-only user
    message; the scenario must be recovered from the instruction that started
    the chain and the aggregation must be keyed by call id — not by the latest
    user text (which carries none) and not by arbitrary historical text.
    """

    def _cc14_turn(self, profile, results_in_order, *, error_second=False, drop_second=False):
        first_events = list(profile.produce(request(
            "CC-14: perform two independent native Reads and report both values.", [READ_TOOL])))
        issued = calls(first_events)
        self.assertEqual(len(issued), 2)
        by_path = {c.arguments["file_path"]: c for c in issued}
        call_a = by_path[MULTI_READ_PATHS[0]]
        call_b = by_path[MULTI_READ_PATHS[1]]
        payload_a = {"content": "VALUE_A=alpha-7f3"}
        payload_b = {"content": "VALUE_B=beta-9c1"}
        messages = [
            {"role": "user", "content": "CC-14: perform two independent native Reads and report both values."},
            {"role": "assistant", "content": [
                {"type": "tool_use", "id": call_a.call_id, "name": call_a.name, "input": call_a.arguments},
                {"type": "tool_use", "id": call_b.call_id, "name": call_b.name, "input": call_b.arguments},
            ]},
        ]
        blocks, receipts = [], []
        for call, payload, is_error in ((call_a, payload_a, False), (call_b, payload_b, error_second)):
            if drop_second and call is call_b:
                continue
            blocks.append({"type": "tool_result", "tool_use_id": call.call_id,
                           "content": json.dumps(payload), **({"is_error": True} if is_error else {})})
            receipts.append(ToolResultEnvelope(call.call_id, call.name, payload, is_error))
        # client may return results in any order
        if results_in_order == "reversed":
            blocks.reverse()
            receipts.reverse()
        messages.append({"role": "user", "content": blocks})
        history = list(reversed(receipts)) if results_in_order == "reversed" else list(receipts)
        events = list(profile.produce(request(
            "CC-14: perform two independent native Reads and report both values.", [READ_TOOL],
            tool_results=receipts, history=history, messages=messages, nonce="cont-nonce")))
        return issued, receipts, events

    def test_cc14_full_batch_continuation_is_labelled_cc14_not_cc07(self):
        issued, receipts, events = self._cc14_turn(LabUpstream(), "issued")
        text = texts(events)
        self.assertIn("CC-14", text, "the continuation must recover its scenario from the chain origin")
        self.assertNotIn("CC-07", text)
        for receipt in receipts:
            self.assertIn(receipt.call_id, text, "every accepted result must be identified by call id")
        self.assertIn("VALUE_A=alpha-7f3", text)
        self.assertIn("VALUE_B=beta-9c1", text)
        self.assertFalse(calls(events), "a completed continuation must not re-issue calls")

    def test_cc14_reversed_result_order_reports_both_values(self):
        issued, receipts, events = self._cc14_turn(LabUpstream(), "reversed")
        text = texts(events)
        self.assertIn("CC-14", text)
        self.assertIn("VALUE_A=alpha-7f3", text)
        self.assertIn("VALUE_B=beta-9c1", text)
        for receipt in receipts:
            self.assertIn(receipt.call_id, text)

    def test_cc14_partial_result_is_represented_accurately(self):
        issued, receipts, events = self._cc14_turn(LabUpstream(), "issued", drop_second=True)
        text = texts(events)
        self.assertIn("partial", text.lower())
        self.assertIn(receipts[0].call_id, text)
        pending = issued[1].call_id
        self.assertIn(pending, text, "the pending call must be named, not fabricated")
        self.assertNotIn("VALUE_B=beta-9c1", text, "a missing value must never be fabricated")
        self.assertFalse(calls(events), "partial completion must not re-issue calls")

    def test_cc14_error_result_is_not_a_success(self):
        issued, receipts, events = self._cc14_turn(LabUpstream(), "issued", error_second=True)
        text = texts(events)
        self.assertIn("CC-06", text)
        self.assertIn(receipts[1].call_id, text)
        self.assertIn(receipts[0].call_id, text, "the accepted sibling is reported, not conflated")
        self.assertNotIn("CC-14 independent Read continuation", text)
        self.assertFalse(calls(events), "an errored result must not trigger a retry")

    def test_cc14_replayed_continuation_is_deterministic(self):
        profile = LabUpstream()
        _issued, _receipts, first = self._cc14_turn(profile, "issued")
        _issued2, _receipts2, second = self._cc14_turn(profile, "issued")
        self.assertEqual(texts(first), texts(second), "identical inputs must produce identical output")

    def test_continuation_ignores_unrelated_historical_text(self):
        """An older CC-08 instruction earlier in the transcript must not
        hijack a later CC-14 chain, and the older chain's results must not
        leak into the final aggregation."""
        profile = LabUpstream()
        old_events = list(profile.produce(request("CC-08 sequential chain: read lab-fixture.txt.", [READ_TOOL])))
        old_call = calls(old_events)[0]
        messages = [
            {"role": "user", "content": "CC-08 sequential chain: read lab-fixture.txt."},
            {"role": "assistant", "content": [{"type": "tool_use", "id": old_call.call_id,
                                               "name": old_call.name, "input": old_call.arguments}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": old_call.call_id,
                                          "content": json.dumps({"content": "old-chain-value"})}]},
            {"role": "user", "content": "CC-14: perform two independent native Reads and report both."},
        ]
        new_events = list(profile.produce(request("CC-14: perform two independent native Reads and report both.",
                                                  [READ_TOOL], nonce="newchain1")))
        new_calls = calls(new_events)
        messages.append({"role": "assistant", "content": [
            {"type": "tool_use", "id": c.call_id, "name": c.name, "input": c.arguments} for c in new_calls]})
        receipts = [ToolResultEnvelope(c.call_id, c.name, {"content": f"VALUE-{i}"}, False)
                    for i, c in enumerate(new_calls)]
        messages.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": r.call_id, "content": json.dumps(r.result)}
            for r in receipts]})
        history = [ToolResultEnvelope(old_call.call_id, old_call.name, {"content": "old-chain-value"}, False)] + receipts
        events = list(profile.produce(request("CC-14: perform two independent native Reads and report both.",
                                              [READ_TOOL], tool_results=receipts, history=history,
                                              messages=messages, nonce="mix-nonce")))
        text = texts(events)
        self.assertIn("CC-14", text)
        self.assertIn(receipts[0].call_id, text)
        self.assertIn(receipts[1].call_id, text)
        self.assertNotIn(old_call.call_id, text, "an older chain's call must not leak into the answer")
        self.assertNotIn("old-chain-value", text)

    def test_multi_result_without_transcript_chain_still_reports_call_ids(self):
        receipts = [ToolResultEnvelope("call_x_0", "Read", {"content": "v1"}, False),
                    ToolResultEnvelope("call_x_1", "Read", {"content": "v2"}, False)]
        events = list(LabUpstream().produce(request(
            "summarize", [READ_TOOL], tool_results=receipts, history=receipts)))
        text = texts(events)
        self.assertIn("call_x_0", text)
        self.assertIn("call_x_1", text)
        self.assertIn("v1", text)
        self.assertIn("v2", text)
        self.assertNotIn("CC-07", text, "no scenario may be claimed without chain evidence")

    def test_openai_shape_cc14_continuation_correlates_via_tool_calls(self):
        """The OpenAI transcript shape (assistant.tool_calls + role=tool
        results) must correlate identically to the Anthropic block shape."""
        profile = LabUpstream()
        issued = calls(list(profile.produce(request(
            "CC-14: two independent Reads.", [READ_TOOL]))))
        by_path = {c.arguments["file_path"]: c for c in issued}
        call_a, call_b = by_path[MULTI_READ_PATHS[0]], by_path[MULTI_READ_PATHS[1]]
        messages = [
            {"role": "user", "content": "CC-14: two independent Reads."},
            {"role": "assistant", "content": None, "tool_calls": [
                {"id": call_a.call_id, "type": "function",
                 "function": {"name": call_a.name, "arguments": json.dumps(call_a.arguments)}},
                {"id": call_b.call_id, "type": "function",
                 "function": {"name": call_b.name, "arguments": json.dumps(call_b.arguments)}}]},
            {"role": "tool", "tool_call_id": call_b.call_id, "content": json.dumps({"content": "VALUE_B=beta"})},
            {"role": "tool", "tool_call_id": call_a.call_id, "content": json.dumps({"content": "VALUE_A=alpha"})},
        ]
        receipts = [ToolResultEnvelope(call_b.call_id, call_b.name, {"content": "VALUE_B=beta"}, False),
                    ToolResultEnvelope(call_a.call_id, call_a.name, {"content": "VALUE_A=alpha"}, False)]
        events = list(profile.produce(request("CC-14: two independent Reads.", [READ_TOOL],
                                              tool_results=receipts, history=receipts, messages=messages)))
        text = texts(events)
        self.assertIn("CC-14", text)
        self.assertIn("VALUE_A=alpha", text)
        self.assertIn("VALUE_B=beta", text)
        self.assertIn(call_a.call_id, text)
        self.assertIn(call_b.call_id, text)


class SequentialChainContracts(unittest.TestCase):
    """CC-08: the second fixture is selected ONLY from the accepted first
    result, and only from the closed {answer, zero} selector set."""

    PROMPT = "CC-08 sequential chain: read lab-fixture.txt, then read the selected fixture."

    def _hop(self, payload, is_error=False, nonce="seq1"):
        """Issue the first Read, feed one client result, return the events."""
        profile = LabUpstream()
        first_events = list(profile.produce(request(self.PROMPT, [READ_TOOL], nonce=nonce)))
        first = calls(first_events)[0]
        self.assertEqual(first.arguments["file_path"], "lab-fixture.txt")
        content = payload if isinstance(payload, str) else json.dumps(payload)
        block = {"type": "tool_result", "tool_use_id": first.call_id, "content": content}
        if is_error:
            block["is_error"] = True
        messages = [
            {"role": "user", "content": self.PROMPT},
            {"role": "assistant", "content": [{"type": "tool_use", "id": first.call_id,
                                               "name": first.name, "input": first.arguments}]},
            {"role": "user", "content": [block]},
        ]
        result = payload if isinstance(payload, dict) else {"content": payload}
        receipt = ToolResultEnvelope(first.call_id, first.name, result, is_error)
        events = list(profile.produce(request(self.PROMPT, [READ_TOOL], tool_results=[receipt],
                                              history=[receipt], messages=messages,
                                              nonce=nonce + "-b")))
        return first, events

    def test_selector_answer_selects_answer_fixture(self):
        first, events = self._hop("line1\nNEXT_FIXTURE=answer\n")
        emitted = calls(events)
        self.assertEqual(len(emitted), 1)
        self.assertEqual(emitted[0].arguments["file_path"], "lab-fixture-answer.txt")
        self.assertNotEqual(emitted[0].call_id, first.call_id)

    def test_structured_selector_zero_selects_zero_fixture(self):
        _first, events = self._hop({"value": "zero"})
        emitted = calls(events)
        self.assertEqual(len(emitted), 1)
        self.assertEqual(emitted[0].arguments["file_path"], "lab-fixture-zero.txt")

    def test_traversal_selector_never_shapes_a_path(self):
        _first, events = self._hop({"content": "NEXT_FIXTURE=../../etc/passwd"})
        self.assertFalse(calls(events), "a traversal selector must not produce any tool call")
        text = texts(events)
        self.assertIn("halted", text)
        self.assertNotIn("etc/passwd", "".join(str(c.arguments) for c in calls(events)))

    def test_structured_traversal_value_is_rejected(self):
        _first, events = self._hop({"value": "../../etc/passwd"})
        self.assertFalse(calls(events))
        self.assertIn("halted", texts(events))

    def test_missing_selector_halts_the_chain_explicitly(self):
        _first, events = self._hop({"content": "all done, nothing selected"})
        self.assertFalse(calls(events))
        self.assertIn("halted", texts(events))

    def test_oversized_selector_halts_the_chain(self):
        _first, events = self._hop({"content": "NEXT_FIXTURE=" + "z" * 9000})
        self.assertFalse(calls(events))
        self.assertIn("halted", texts(events))

    def test_denied_first_result_is_not_retried_and_chain_stops(self):
        _first, events = self._hop({"content": "NEXT_FIXTURE=zero"}, is_error=True)
        text = texts(events)
        self.assertIn("CC-06", text)
        self.assertFalse(calls(events), "a denied first result must not continue the chain")


class PermissionLifecycleContracts(unittest.TestCase):
    """Approval / denial outcomes at the protocol-fixture level. The gateway
    never fabricates an approval decision and never retries a denied call."""

    def test_approved_write_result_is_echoed_once_without_retry(self):
        profile = LabUpstream()
        issued = calls(list(profile.produce(request(
            "CC-05: create lab-disposable-write.txt.", [EDIT_TOOL, WRITE_TOOL]))))
        self.assertEqual(len(issued), 1)
        write = issued[0]
        payload = {"content": "created by claude-code-lab mock; nonce=perm-nonce\n", "bytes": 51}
        receipt = ToolResultEnvelope(write.call_id, write.name, payload, False)
        messages = [
            {"role": "user", "content": "CC-05: create lab-disposable-write.txt."},
            {"role": "assistant", "content": [{"type": "tool_use", "id": write.call_id,
                                               "name": write.name, "input": write.arguments}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": write.call_id,
                                          "content": json.dumps(payload)}]},
        ]
        events = list(profile.produce(request("CC-05: create lab-disposable-write.txt.",
                                              [EDIT_TOOL, WRITE_TOOL], tool_results=[receipt],
                                              history=[receipt], messages=messages, nonce="perm-c")))
        text = texts(events)
        self.assertIn("CC-04", text)
        self.assertIn(write.call_id, text)
        self.assertFalse(calls(events), "an approved, completed operation must not be re-requested")

    def test_explicitly_denied_write_is_never_retried_or_substituted(self):
        profile = LabUpstream()
        issued = calls(list(profile.produce(request(
            "CC-05: create lab-disposable-write.txt.", [WRITE_TOOL]))))
        write = issued[0]
        receipt = ToolResultEnvelope(write.call_id, write.name, {"error": "denied by user"}, True)
        events = list(profile.produce(request("CC-05: create lab-disposable-write.txt.",
                                              [WRITE_TOOL], tool_results=[receipt],
                                              history=[receipt])))
        text = texts(events)
        self.assertIn("CC-06", text)
        self.assertIn(write.call_id, text)
        self.assertFalse(calls(events), "a denied Write must not be retried or substituted by Edit")

    def test_edit_error_result_flow_without_read_before_edit_is_cc06(self):
        """A client that enforces read-before-edit and refuses the Edit must
        produce an error result; the lab reports it and never retries."""
        profile = LabUpstream()
        issued = calls(list(profile.produce(request(
            "CC-13: replace EDIT_BEFORE with EDIT_AFTER in lab-edit-fixture.txt.", [EDIT_TOOL]))))
        edit = issued[0]
        receipt = ToolResultEnvelope(edit.call_id, edit.name,
                                     {"error": "File has not been read yet"}, True)
        events = list(profile.produce(request("CC-13: replace EDIT_BEFORE.", [EDIT_TOOL],
                                              tool_results=[receipt], history=[receipt])))
        text = texts(events)
        self.assertIn("CC-06", text)
        self.assertIn(edit.call_id, text)
        self.assertFalse(calls(events))

    def test_edit_request_never_targets_a_path_outside_the_disposable_fixture(self):
        for prompt in ("CC-13: edit /etc/passwd and remove the root line.",
                       "CC-13: edit ../../outside.txt",
                       "CC-13: replace EDIT_BEFORE with EDIT_AFTER in lab-edit-fixture.txt."):
            with self.subTest(prompt=prompt):
                emitted = calls(list(LabUpstream().produce(request(prompt, [EDIT_TOOL]))))
                self.assertEqual(len(emitted), 1)
                path = emitted[0].arguments["file_path"]
                self.assertEqual(path, "lab-edit-fixture.txt")

    def test_result_after_denial_is_rejected_by_the_store(self):
        store = Store()
        session = store.get_session("deny-session", create=True)
        turn = store.start_turn(session, "m")
        store.register_call(turn, "call_deny", "Write", {"file_path": "lab-disposable-write.txt"})
        store.deny_call(session, "call_deny", "explicit user denial")
        with self.assertRaises(GatewayError) as ctx:
            store.submit_result(session, "call_deny", {"content": "late"}, False)
        self.assertEqual(ctx.exception.code, "result_after_denial")
        self.assertEqual(store.find_call(session, "call_deny")[1].state, CallState.DENIED)


class McpSelectionContracts(unittest.TestCase):
    """BUG-03: an ambiguous fixture registry must be resolvable by EXACT name.

    Only the explicitly named, client-supplied fixture tool may be selected.
    Loose substring matching, prefixes of longer names, and non-fixture tools
    are never selections.
    """

    FIXTURE_B = {
        "name": "mcp__other__fixture_value",
        "description": "A different project fixture. Test only.",
        "input_schema": {
            "type": "object",
            "properties": {"key": {"type": "string", "enum": ["answer", "zero"]}},
            "required": ["key"],
            "additionalProperties": False,
        },
    }
    PROMPT = "CC-09: call the project fixture tool with key answer and report the result."

    def test_ambiguous_registry_without_a_name_refuses(self):
        events = list(LabUpstream().produce(request(self.PROMPT, [FIXTURE_TOOL, self.FIXTURE_B])))
        self.assertFalse(calls(events))
        text = texts(events)
        self.assertIn("CC-09", text)
        self.assertIn(FIXTURE_TOOL["name"], text)
        self.assertIn(self.FIXTURE_B["name"], text)

    def test_ambiguous_registry_with_exact_name_selects_that_tool(self):
        for named, registry in ((FIXTURE_TOOL, [self.FIXTURE_B, FIXTURE_TOOL]),
                                (self.FIXTURE_B, [FIXTURE_TOOL, self.FIXTURE_B])):
            with self.subTest(named=named["name"]):
                prompt = f"CC-09: call {named['name']} with key answer and report the result."
                emitted = calls(list(LabUpstream().produce(request(prompt, registry))))
                self.assertEqual(len(emitted), 1)
                self.assertEqual(emitted[0].name, named["name"])
                self.assertEqual(emitted[0].arguments, {"key": "answer"})

    def test_name_embedded_in_a_longer_identifier_is_not_a_selection(self):
        prompt = f"CC-09: call {FIXTURE_TOOL['name']}_extra with key answer."
        events = list(LabUpstream().produce(request(prompt, [FIXTURE_TOOL, self.FIXTURE_B])))
        self.assertFalse(calls(events), "a prefix of a longer name must never match")
        self.assertIn("CC-09", texts(events))

    def test_naming_a_non_fixture_tool_is_not_a_fixture_selection(self):
        prompt = "CC-09: use the Read tool instead of the fixtures."
        events = list(LabUpstream().produce(request(prompt, [FIXTURE_TOOL, self.FIXTURE_B, READ_TOOL])))
        self.assertFalse(calls(events), "Read is not an approved fixture tool")
        self.assertIn("CC-09", texts(events))

    def test_two_exact_fixture_names_remain_ambiguous(self):
        prompt = f"CC-09: choose between {FIXTURE_TOOL['name']} and {self.FIXTURE_B['name']}."
        events = list(LabUpstream().produce(request(prompt, [FIXTURE_TOOL, self.FIXTURE_B])))
        self.assertFalse(calls(events))
        self.assertIn("CC-09", texts(events))

    def test_cc10_ambiguous_registry_requires_an_exact_name(self):
        prompt = "CC-10: invoke the fixture mcp tool through the normal lifecycle."
        events = list(LabUpstream().produce(request(prompt, [FIXTURE_TOOL, self.FIXTURE_B])))
        self.assertFalse(calls(events), "the old loose echo-preference must be gone")
        self.assertIn("CC-10", texts(events))
        prompt = f"CC-10: invoke {self.FIXTURE_B['name']} through the normal lifecycle."
        emitted = calls(list(LabUpstream().produce(request(prompt, [FIXTURE_TOOL, self.FIXTURE_B]))))
        self.assertEqual(len(emitted), 1)
        self.assertEqual(emitted[0].name, self.FIXTURE_B["name"])

    def test_single_fixture_tool_needs_no_disambiguation(self):
        emitted = calls(list(LabUpstream().produce(request(self.PROMPT, [FIXTURE_TOOL]))))
        self.assertEqual(len(emitted), 1)
        self.assertEqual(emitted[0].name, FIXTURE_TOOL["name"])


if __name__ == "__main__":
    unittest.main()


class ReplayDispatchSafety(unittest.TestCase):
    def chain(self, *, answered=False):
        messages = [{"role": "user", "content": "CC-09 fixture_value"},
                    {"role": "assistant", "content": [
                        {"type": "tool_use", "id": "already-issued", "name": FIXTURE_TOOL["name"],
                         "input": {"key": "answer"}}]}]
        if answered:
            messages.append({"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "already-issued", "content": "42"}]})
        return messages

    def test_pending_chain_is_not_reissued_with_a_new_call_id(self):
        events = list(LabUpstream().produce(request("unused", [FIXTURE_TOOL], messages=self.chain())))
        self.assertEqual(calls(events), [])
        self.assertIn("uncertain", texts(events))

    def test_historical_completed_chain_is_not_reissued(self):
        events = list(LabUpstream().produce(request("unused", [FIXTURE_TOOL],
                                                 messages=self.chain(answered=True))))
        self.assertEqual(calls(events), [])

    def test_new_explicit_instruction_can_repeat_identical_arguments(self):
        messages = self.chain(answered=True) + [{"role": "user", "content": "CC-09 fixture_value again"}]
        events = list(LabUpstream().produce(request("unused", [FIXTURE_TOOL], messages=messages)))
        self.assertEqual(len(calls(events)), 1)

    def test_chat_pending_chain_is_not_reissued(self):
        messages = [{"role": "user", "content": "CC-09 fixture_value"},
                    {"role": "assistant", "content": None, "tool_calls": [
                        {"id": "already-issued", "type": "function", "function": {
                            "name": FIXTURE_TOOL["name"], "arguments": '{"key":"answer"}'}}]}]
        events = list(LabUpstream().produce(request("unused", [FIXTURE_TOOL], messages=messages)))
        self.assertEqual(calls(events), [])
