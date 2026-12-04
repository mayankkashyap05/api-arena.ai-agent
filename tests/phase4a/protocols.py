"""Anthropic/OpenAI protocol conformance for the mock + lab surfaces.

Group A (stdlib). Asserts the documented event grammar, stop reasons, usage,
named ping events, beta-header pass-through, and explicit mock identity.
"""
from __future__ import annotations

import json
import unittest

from .base import (ADMIN, FIX_ECHO, FIX_READ, READ_TOOL, TOKEN, run_gateway,
                   stop_gateway)
from tests.harness import SSEStream, http


class AnthropicSurface(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw, cls.base = run_gateway("lab")

    @classmethod
    def tearDownClass(cls):
        stop_gateway(cls.gw)

    def _sse(self, body, headers=None, token=TOKEN):
        st = SSEStream(self.base + "/v1/messages", body, token=token, headers=headers)
        st.read_all()
        return st

    def test_message_grammar_is_complete(self):
        st = self._sse({"model": "lab-mock-claude", "max_tokens": 32, "stream": True,
                        "messages": [{"role": "user", "content": "hello"}]})
        ev = st.events()
        self.assertEqual(ev[0], "message_start")
        self.assertEqual(ev[-1], "message_stop")
        self.assertIn("message_delta", ev)
        starts = [f for f in st.frames if f[1] == "content_block_start"]
        stops = [f for f in st.frames if f[1] == "content_block_stop"]
        self.assertEqual(len(starts), len(stops), "every content block must be closed")
        md = [f[2] for f in st.frames if f[1] == "message_delta"][-1]
        self.assertIn(md["delta"]["stop_reason"], ("end_turn", "tool_use", "max_tokens", "stop_sequence"))
        self.assertIn("output_tokens", md["usage"])

    def test_tool_use_stop_reason_and_input_json_delta(self):
        st = self._sse({"model": "lab-mock-claude", "max_tokens": 64, "stream": True,
                        "tools": [READ_TOOL], "messages": [{"role": "user", "content": "read the file"}]})
        md = [f[2] for f in st.frames if f[1] == "message_delta"][-1]
        self.assertEqual(md["delta"]["stop_reason"], "tool_use")
        deltas = [f[2]["delta"] for f in st.frames
                  if f[1] == "content_block_delta" and f[2]["delta"]["type"] == "input_json_delta"]
        self.assertTrue(deltas, "tool input must arrive as input_json_delta fragments")
        joined = "".join(d["partial_json"] for d in deltas)
        self.assertEqual(set(json.loads(joined)), {"file_path", "nonce"})

    def test_named_ping_event_is_sent_during_quiet_stream(self):
        """Heartbeats are `event: ping`, not bare SSE comments (Anthropic emits named pings;
        a comment-only heartbeat is invisible to some client parsers)."""
        gw2, base2 = run_gateway("mock", heartbeat_ms=150)
        self.addCleanup(lambda: stop_gateway(gw2))
        st = SSEStream(base2 + "/v1/messages", {
            "model": "mock-claude-model", "max_tokens": 16, "stream": True,
            "messages": [{"role": "user", "content": "x"}], "_scenario": "quiet"}, token=TOKEN)
        st.read_until(lambda fr: fr[0] == "ping", max_frames=500)
        pings = [f for f in st.frames if f[1] == "ping"]
        self.assertTrue(pings)
        self.assertEqual(pings[0][2]["type"], "ping")
        st.close()

    def test_beta_header_passthrough_does_not_break_requests(self):
        st = self._sse({"model": "lab-mock-claude", "max_tokens": 16, "stream": True,
                        "messages": [{"role": "user", "content": "hi"}]},
                       headers={"anthropic-beta": "prompt-caching-2024-07-31,"
                                                  "some-future-beta-2099-01-01",
                                "anthropic-version": "2023-06-01"})
        self.assertEqual(st.status, 200)
        self.assertEqual(st.events()[0], "message_start")

    def test_unknown_beta_headers_are_not_allowlisted(self):
        """The gateway must not reject headers it does not recognise (docs: header sets change)."""
        st = self._sse({"model": "lab-mock-claude", "max_tokens": 16, "stream": True,
                        "messages": [{"role": "user", "content": "hi"}]},
                       headers={"anthropic-beta": "brand-new-beta-nobody-knows"})
        self.assertEqual(st.status, 200)

    def test_message_start_carries_mock_model_identity(self):
        st = self._sse({"model": "lab-mock-claude", "max_tokens": 16, "stream": True,
                        "messages": [{"role": "user", "content": "hi"}]})
        ms = st.frames[0][2]
        self.assertEqual(ms["message"]["model"], "lab-mock-claude")
        self.assertTrue(ms["message"]["id"].startswith("msg_"))

    def test_count_tokens_endpoint(self):
        code, body = http("POST", self.base + "/v1/messages/count_tokens",
                          {"model": "lab-mock-claude", "messages": [{"role": "user", "content": "word " * 50}]})
        self.assertEqual(code, 200)
        self.assertGreater(body["input_tokens"], 1)

    def test_models_endpoint(self):
        code, body = http("GET", self.base + "/v1/models")
        self.assertEqual(code, 200)
        self.assertIsInstance(body["data"], list)
        self.assertTrue(any(m["id"] == "lab-mock-claude" for m in body["data"]))

    def test_head_api_hello(self):
        code, _, payload = http("HEAD", self.base + "/api/hello", raw=True)
        self.assertEqual(code, 200)

    def test_error_shape_matches_anthropic(self):
        code, body = http("POST", self.base + "/v1/messages", {"messages": []})
        self.assertEqual(code, 400)
        self.assertEqual(body["type"], "error")
        self.assertIn("error", body)
        self.assertIn("type", body["error"])
        self.assertIn("message", body["error"])

    def test_unsupported_reasoning_and_caching_are_documented_not_silent(self):
        """Reasoning/caching are explicitly unsupported: requests must succeed without
        pretending to apply them, and /health must say so."""
        code, health = http("GET", self.base + "/health")
        caps = health["upstream"]
        self.assertIn("supports_reasoning", caps)
        self.assertFalse(caps["supports_reasoning"])
        self.assertIn("supports_prompt_caching", caps)
        self.assertFalse(caps["supports_prompt_caching"])

    def test_health_labels_mock_identity(self):
        code, health = http("GET", self.base + "/health")
        self.assertTrue(health["is_mock"])
        self.assertFalse(health["upstream"]["is_real_model"])
        self.assertFalse(health["upstream"]["is_arena"])


class OpenAICompatibleSurface(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw, cls.base = run_gateway("lab")

    @classmethod
    def tearDownClass(cls):
        stop_gateway(cls.gw)

    def test_chat_completions_nonstream(self):
        code, body = http("POST", self.base + "/v1/chat/completions", {
            "model": "lab-mock-claude", "messages": [{"role": "user", "content": "hi"}]})
        self.assertEqual(code, 200)
        self.assertEqual(body["object"], "chat.completion")
        self.assertTrue(body["choices"][0]["message"]["content"])

    def test_chat_completions_stream_terminates_with_done(self):
        st = SSEStream(self.base + "/v1/chat/completions", {
            "model": "lab-mock-claude", "stream": True,
            "messages": [{"role": "user", "content": "hi"}]}, token=TOKEN)
        st.read_all()
        payloads = [f[2] for f in st.frames]
        self.assertIn("[DONE]", payloads)
        self.assertEqual(payloads[-1], "[DONE]", "the stream must end with data: [DONE]")
        first = st.frames[0][2]
        self.assertEqual(first["object"], "chat.completion.chunk")

    def test_chat_tool_calls_are_well_formed(self):
        tool = {"type": "function", "function": {
            "name": "Read", "description": "read",
            "parameters": {"type": "object",
                           "properties": {"file_path": {"type": "string"},
                                          "nonce": {"type": "string"}},
                           "required": ["file_path"]}}}
        code, body = http("POST", self.base + "/v1/chat/completions", {
            "model": "lab-mock-claude", "messages": [{"role": "user", "content": "read the file"}],
            "tools": [tool]})
        self.assertEqual(code, 200)
        choice = body["choices"][0]
        self.assertEqual(choice["finish_reason"], "tool_calls")
        call = choice["message"]["tool_calls"][0]
        self.assertEqual(call["function"]["name"], "Read")
        json.loads(call["function"]["arguments"])       # must be valid JSON

    def test_responses_stream_typed_events(self):
        st = SSEStream(self.base + "/v1/responses", {
            "model": "lab-mock-claude", "stream": True, "input": "hi"}, token=TOKEN)
        st.read_all()
        types = [f[2]["type"] for f in st.frames]
        self.assertEqual(types[0], "response.created")
        self.assertEqual(types[-1], "response.completed")
        self.assertIn("response.output_text.delta", types)
        seq = [f[2]["sequence_number"] for f in st.frames if isinstance(f[2], dict) and "sequence_number" in f[2]]
        self.assertEqual(seq, sorted(seq), "sequence_number must increase")
        self.assertEqual(len(seq), len(set(seq)))

    def test_responses_function_call_lifecycle(self):
        st = SSEStream(self.base + "/v1/responses", {
            "model": "lab-mock-claude", "stream": True, "input": "read the file",
            "tools": [{"type": "function", "name": "Read", "description": "read",
                       "parameters": {"type": "object",
                                      "properties": {"file_path": {"type": "string"},
                                                     "nonce": {"type": "string"}},
                                      "required": ["file_path"]}}]}, token=TOKEN)
        st.read_all()
        types = [f[2]["type"] for f in st.frames]
        self.assertIn("response.function_call_arguments.delta", types)
        self.assertIn("response.function_call_arguments.done", types)
        done = [f[2] for f in st.frames if f[2]["type"] == "response.function_call_arguments.done"][0]
        json.loads(done["arguments"])

    def test_responses_unsupported_parameters_are_explicit(self):
        for bad in ({"background": True}, {"previous_response_id": "resp_1"},
                    {"tools": [{"type": "web_search"}]}):
            body = {"model": "lab-mock-claude", "input": "hi"}
            body.update(bad)
            code, payload = http("POST", self.base + "/v1/responses", body)
            self.assertEqual(code, 400, f"{bad} must be rejected explicitly")
            self.assertEqual(payload["error"]["type"], "invalid_request_error")

    def test_responses_nonstream(self):
        code, body = http("POST", self.base + "/v1/responses",
                          {"model": "lab-mock-claude", "input": "hi"})
        self.assertEqual(code, 200)
        self.assertEqual(body["object"], "response")
        self.assertEqual(body["status"], "completed")


if __name__ == "__main__":
    unittest.main()
