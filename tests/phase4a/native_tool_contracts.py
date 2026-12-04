"""Network-free regressions for native tool and MCP continuation contracts."""
from __future__ import annotations

import json
import tempfile
import unittest

from gateway.errors import GatewayError
from gateway.state import CallState, Store
from gateway.upstream.base import ToolResultEnvelope, UpstreamRequest
from gateway.upstream.lab import LabUpstream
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


if __name__ == "__main__":
    unittest.main()
