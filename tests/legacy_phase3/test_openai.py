"""Group G: OpenAI Chat Completions. Group H: Chat streaming.
Group I: OpenAI Responses. Includes multi-call and sequential tool lifecycles."""
from __future__ import annotations

import json
import unittest

from tests.harness import Running, SSEStream, http
from fixtures.tools import OPENAI_TOOLS

CHAT = {"model": "mock-gpt-model", "messages": [{"role": "user", "content": "hello"}]}


class TestChatCompletions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw = Running()

    @classmethod
    def tearDownClass(cls):
        cls.gw.stop()

    def test_g1_text_nonstream(self):
        s, b = http("POST", self.gw.base + "/v1/chat/completions", CHAT)
        self.assertEqual(s, 200)
        self.assertEqual(b["object"], "chat.completion")
        self.assertEqual(b["choices"][0]["message"]["role"], "assistant")
        self.assertEqual(b["choices"][0]["finish_reason"], "stop")
        self.assertIn("total_tokens", b["usage"])

    def test_g2_tool_call_nonstream(self):
        s, b = http("POST", self.gw.base + "/v1/chat/completions",
                    {**CHAT, "tools": OPENAI_TOOLS, "_scenario": "tool_one"},
                    headers={"X-Gateway-Session": "sess_chat1"})
        self.assertEqual(s, 200)
        msg = b["choices"][0]["message"]
        self.assertEqual(b["choices"][0]["finish_reason"], "tool_calls")
        tc = msg["tool_calls"][0]
        self.assertTrue(tc["id"].startswith("call_"))
        self.assertEqual(tc["function"]["name"], "fixture_read")
        args = json.loads(tc["function"]["arguments"])
        self.assertIn("nonce", args)

        # continuation with role:tool
        s2, b2 = http("POST", self.gw.base + "/v1/chat/completions", {
            "model": "mock-gpt-model", "tools": OPENAI_TOOLS, "_scenario": "tool_continue",
            "messages": [{"role": "user", "content": "read"}, msg,
                         {"role": "tool", "tool_call_id": tc["id"],
                          "content": json.dumps({"key": "alpha", "value": 61})}]},
            headers={"X-Gateway-Session": "sess_chat1"})
        self.assertEqual(s2, 200)
        text = b2["choices"][0]["message"]["content"]
        self.assertIn("61", text)

    def test_g3_multiple_tool_calls(self):
        s, b = http("POST", self.gw.base + "/v1/chat/completions",
                    {**CHAT, "tools": OPENAI_TOOLS, "_scenario": "tool_multi"},
                    headers={"X-Gateway-Session": "sess_chat2"})
        tcs = b["choices"][0]["message"]["tool_calls"]
        self.assertEqual(len(tcs), 2)
        self.assertNotEqual(tcs[0]["id"], tcs[1]["id"])
        keys = sorted(json.loads(t["function"]["arguments"])["key"] for t in tcs)
        self.assertEqual(keys, ["alpha", "beta"])

    def test_g4_streaming_chunks(self):
        st = SSEStream(self.gw.base + "/v1/chat/completions", {**CHAT, "stream": True, "_scenario": "text_stream"})
        st.read_all()
        datas = [d for d in st.datas() if d]
        self.assertEqual(st.events(), ["message"] * len(st.events()))  # chat uses data-only frames
        self.assertEqual(datas[-1], "[DONE]")
        chunks = [d for d in datas[:-1] if isinstance(d, dict) and d.get("choices")]
        text = "".join(c["choices"][0]["delta"].get("content", "") for c in chunks if c["choices"][0]["delta"])
        self.assertIn("incrementally", text)
        final = [d for d in datas[:-1] if isinstance(d, dict) and d.get("choices") and d["choices"][0].get("finish_reason")]
        self.assertEqual(final[-1]["choices"][0]["finish_reason"], "stop")

    def test_h1_streaming_tool_call_argument_deltas(self):
        st = SSEStream(self.gw.base + "/v1/chat/completions",
                       {**CHAT, "stream": True, "tools": OPENAI_TOOLS, "_scenario": "tool_one"})
        st.read_all()
        chunks = [d for d in st.datas() if isinstance(d, dict) and d.get("choices")]
        tcs = [c["choices"][0]["delta"]["tool_calls"][0] for c in chunks
               if c["choices"][0]["delta"].get("tool_calls")]
        self.assertGreaterEqual(len(tcs), 2)  # header + argument deltas
        args = "".join(t.get("function", {}).get("arguments", "") for t in tcs)
        self.assertEqual(json.loads(args)["key"], "alpha")
        final = [d for d in st.datas() if isinstance(d, dict) and d.get("choices") and d["choices"][0].get("finish_reason")]
        self.assertEqual(final[-1]["choices"][0]["finish_reason"], "tool_calls")

    def test_g5_unknown_tool_result_rejected(self):
        s, b = http("POST", self.gw.base + "/v1/chat/completions", {
            "model": "mock-gpt-model", "tools": OPENAI_TOOLS,
            "messages": [{"role": "user", "content": "x"},
                         {"role": "tool", "tool_call_id": "call_ghost", "content": "{}"}]},
            headers={"X-Gateway-Session": "sess_chat3"})
        self.assertEqual(s, 404)
        self.assertIn("unknown_call_id", json.dumps(b))


class TestResponses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw = Running()

    @classmethod
    def tearDownClass(cls):
        cls.gw.stop()

    def test_i1_text_nonstream(self):
        s, b = http("POST", self.gw.base + "/v1/responses",
                    {"model": "mock-gpt-model", "input": "hello"})
        self.assertEqual(s, 200)
        self.assertEqual(b["object"], "response")
        self.assertEqual(b["status"], "completed")
        item = b["output"][0]
        self.assertEqual(item["type"], "message")
        self.assertEqual(item["content"][0]["type"], "output_text")

    def test_i2_function_call_items_and_distinct_ids(self):
        s, b = http("POST", self.gw.base + "/v1/responses",
                    {"model": "mock-gpt-model", "input": "go", "tools": OPENAI_TOOLS,
                     "_scenario": "tool_one"},
                    headers={"X-Gateway-Session": "sess_resp1"})
        fc = [o for o in b["output"] if o["type"] == "function_call"][0]
        self.assertTrue(fc["id"].startswith("fc_"))
        self.assertTrue(fc["call_id"].startswith("call_"))
        self.assertNotEqual(fc["id"], fc["call_id"])     # response item id vs tool call id
        self.assertNotEqual(fc["id"], b["id"])           # vs response id
        args = json.loads(fc["arguments"])

        # continuation via function_call_output item
        s2, b2 = http("POST", self.gw.base + "/v1/responses", {
            "model": "mock-gpt-model", "tools": OPENAI_TOOLS, "_scenario": "tool_continue",
            "input": [{"role": "user", "content": "go"},
                      {"type": "function_call_output", "call_id": fc["call_id"],
                       "output": json.dumps({"key": args["key"], "value": 77})}]},
            headers={"X-Gateway-Session": "sess_resp1"})
        self.assertEqual(s2, 200)
        text = "".join(c["text"] for o in b2["output"] if o["type"] == "message" for c in o["content"])
        self.assertIn("77", text)

    def test_i3_streaming_lifecycle(self):
        st = SSEStream(self.gw.base + "/v1/responses",
                       {"model": "mock-gpt-model", "input": "hello", "stream": True, "_scenario": "text_stream"})
        st.read_all()
        types = [d["type"] for d in st.datas() if isinstance(d, dict) and "type" in d]
        self.assertEqual(types[0], "response.created")
        self.assertIn("response.output_item.added", types)
        self.assertIn("response.output_text.delta", types)
        self.assertEqual(types[-1], "response.completed")
        seq = [d["sequence_number"] for d in st.datas() if isinstance(d, dict) and "sequence_number" in d]
        self.assertEqual(seq, sorted(seq))
        completed = [d for d in st.datas() if isinstance(d, dict) and d["type"] == "response.completed"][0]
        self.assertEqual(completed["response"]["status"], "completed")

    def test_i4_function_call_stream_events(self):
        st = SSEStream(self.gw.base + "/v1/responses",
                       {"model": "mock-gpt-model", "input": "go", "tools": OPENAI_TOOLS,
                        "stream": True, "_scenario": "tool_one"})
        st.read_all()
        types = [d["type"] for d in st.datas() if isinstance(d, dict) and "type" in d]
        self.assertIn("response.function_call_arguments.delta", types)
        self.assertIn("response.function_call_arguments.done", types)
        done = [d for d in st.datas() if isinstance(d, dict)
                and d.get("type") == "response.function_call_arguments.done"][0]
        self.assertEqual(json.loads(done["arguments"])["key"], "alpha")

    def test_i5_background_mode_rejected(self):
        s, b = http("POST", self.gw.base + "/v1/responses",
                    {"model": "mock-gpt-model", "input": "x", "background": True})
        self.assertEqual(s, 400)
        self.assertIn("unsupported_feature", json.dumps(b))

    def test_i6_previous_response_id_rejected(self):
        s, b = http("POST", self.gw.base + "/v1/responses",
                    {"model": "mock-gpt-model", "input": "x", "previous_response_id": "resp_1"})
        self.assertEqual(s, 400)
        self.assertIn("unsupported_feature", json.dumps(b))

    def test_i7_builtin_server_tools_rejected(self):
        s, b = http("POST", self.gw.base + "/v1/responses",
                    {"model": "mock-gpt-model", "input": "x", "tools": [{"type": "web_search"}]})
        self.assertEqual(s, 400)
        self.assertIn("unsupported_feature", json.dumps(b))

    def test_i8_unknown_parameter_rejected(self):
        s, b = http("POST", self.gw.base + "/v1/responses",
                    {"model": "mock-gpt-model", "input": "x", "wibble": 1})
        self.assertEqual(s, 400)
        self.assertIn("unsupported_parameter", json.dumps(b))


if __name__ == "__main__":
    unittest.main()
