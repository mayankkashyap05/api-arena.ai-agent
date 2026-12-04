"""Group D: Anthropic non-streaming. Group E: Anthropic streaming.
Group F: tool lifecycle (non-stream)."""
from __future__ import annotations

import json
import time
import unittest

from tests.harness import TOKEN, Running, SSEStream, http
from fixtures.tools import ANTHROPIC_TOOLS

MSG = {"model": "mock-claude-model", "max_tokens": 256,
       "messages": [{"role": "user", "content": "hello"}]}


def with_tools(**extra):
    b = dict(MSG)
    b["tools"] = ANTHROPIC_TOOLS
    b.update(extra)
    return b


class TestAnthropicNonStream(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw = Running()

    @classmethod
    def tearDownClass(cls):
        cls.gw.stop()

    def test_d1_text_response_shape(self):
        s, b = http("POST", self.gw.base + "/v1/messages", MSG)
        self.assertEqual(s, 200)
        self.assertEqual(b["type"], "message")
        self.assertEqual(b["role"], "assistant")
        self.assertEqual(b["content"][0]["type"], "text")
        self.assertEqual(b["stop_reason"], "end_turn")
        self.assertIn("usage", b)
        self.assertIsInstance(b["usage"]["output_tokens"], int)

    def test_d2_system_string_and_blocks(self):
        b = dict(MSG); b["system"] = "be nice"
        s, r = http("POST", self.gw.base + "/v1/messages", b)
        self.assertEqual(s, 200)
        b["system"] = [{"type": "text", "text": "be nice"}]
        s, r = http("POST", self.gw.base + "/v1/messages", b)
        self.assertEqual(s, 200)

    def test_d3_tool_use_response(self):
        s, b = http("POST", self.gw.base + "/v1/messages", with_tools(_scenario="tool_one"))
        self.assertEqual(s, 200)
        self.assertEqual(b["stop_reason"], "tool_use")
        blk = [c for c in b["content"] if c["type"] == "tool_use"][0]
        self.assertIn("id", blk)
        self.assertEqual(blk["name"], "fixture_read")
        self.assertIsInstance(blk["input"], dict)
        self.assertIn("nonce", blk["input"])

    def _first_call_with_session(self, scenario="tool_one"):
        sid = "sess_roundtrip"
        s, first = http("POST", self.gw.base + "/v1/messages", with_tools(_scenario=scenario),
                        headers={"X-Gateway-Session": sid})
        self.assertEqual(s, 200)
        return sid, first

    def test_d4_full_tool_roundtrip(self):
        sid, first = self._first_call_with_session()
        blk = [c for c in first["content"] if c["type"] == "tool_use"][0]
        follow = {
            "model": "mock-claude-model", "max_tokens": 256, "tools": ANTHROPIC_TOOLS,
            "_scenario": "tool_continue",
            "messages": [
                {"role": "user", "content": "read alpha"},
                {"role": "assistant", "content": first["content"]},
                {"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": blk["id"],
                     "content": json.dumps({"key": blk["input"]["key"], "value": 55})}
                ]},
            ],
        }
        s2, cont = http("POST", self.gw.base + "/v1/messages", follow,
                        headers={"X-Gateway-Session": sid})
        self.assertEqual(s2, 200)
        text = "".join(c.get("text", "") for c in cont["content"] if c["type"] == "text")
        self.assertIn("55", text)
        self.assertIn(blk["id"], text)

    def test_d5_tool_result_error_is_valid_failure(self):
        sid, first = self._first_call_with_session()
        blk = [c for c in first["content"] if c["type"] == "tool_use"][0]
        follow = {
            "model": "mock-claude-model", "max_tokens": 256, "tools": ANTHROPIC_TOOLS,
            "_scenario": "tool_continue",
            "messages": [{"role": "user", "content": "x"},
                         {"role": "assistant", "content": first["content"]},
                         {"role": "user", "content": [{"type": "tool_result", "tool_use_id": blk["id"],
                                                       "content": "boom", "is_error": True}]}],
        }
        s2, cont = http("POST", self.gw.base + "/v1/messages", follow,
                        headers={"X-Gateway-Session": sid})
        self.assertEqual(s2, 200)   # valid tool failure must not 5xx

    def test_d6_unknown_tool_result_rejected(self):
        s, b = http("POST", self.gw.base + "/v1/messages", {
            "model": "m", "max_tokens": 64, "tools": ANTHROPIC_TOOLS,
            "messages": [{"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "call_never_issued", "content": '{"x":1}'}]}]})
        self.assertEqual(s, 404)
        self.assertIn("unknown_call_id", json.dumps(b))

    def test_d7_duplicate_tool_result_rejected(self):
        sid, first = self._first_call_with_session()
        blk = [c for c in first["content"] if c["type"] == "tool_use"][0]
        result_block = {"type": "tool_result", "tool_use_id": blk["id"], "content": '{"v":1}'}
        base = {"model": "m", "max_tokens": 64, "tools": ANTHROPIC_TOOLS, "_scenario": "tool_continue",
                "messages": [{"role": "user", "content": "x"},
                             {"role": "assistant", "content": first["content"]},
                             {"role": "user", "content": [result_block]}]}
        s1, _ = http("POST", self.gw.base + "/v1/messages", base,
                     headers={"X-Gateway-Session": sid})
        self.assertEqual(s1, 200)
        s2, b2 = http("POST", self.gw.base + "/v1/messages", base,
                      headers={"X-Gateway-Session": sid})
        self.assertEqual(s2, 409)
        self.assertIn("duplicate_result", json.dumps(b2))

    def test_d8_malformed_result_rejected(self):
        sid, first = self._first_call_with_session()
        blk = [c for c in first["content"] if c["type"] == "tool_use"][0]
        s2, b2 = http("POST", self.gw.base + "/v1/messages", {
            "model": "m", "max_tokens": 64, "tools": ANTHROPIC_TOOLS,
            "messages": [{"role": "user", "content": [{"type": "tool_result",
                          "tool_use_id": blk["id"], "content": "{not json"}]}]},
            headers={"X-Gateway-Session": sid})
        self.assertEqual(s2, 400)
        self.assertIn("malformed_result", json.dumps(b2))

    def test_d9_model_required(self):
        s, b = http("POST", self.gw.base + "/v1/messages",
                    {"max_tokens": 10, "messages": [{"role": "user", "content": "x"}]})
        self.assertEqual(s, 400)


class TestAnthropicStreaming(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw = Running()

    @classmethod
    def tearDownClass(cls):
        cls.gw.stop()

    def _stream(self, body, headers=None):
        st = SSEStream(self.gw.base + "/v1/messages", body, headers=headers)
        return st.read_all()

    def test_e1_event_sequence(self):
        st = self._stream({**MSG, "stream": True, "_scenario": "text_stream"})
        ev = st.events()
        self.assertEqual(ev[0], "message_start")
        self.assertIn("content_block_start", ev)
        self.assertIn("content_block_delta", ev)
        self.assertIn("content_block_stop", ev)
        self.assertIn("message_delta", ev)
        self.assertEqual(ev[-1], "message_stop")
        # ordering: every delta appears between its block start/stop
        i_start = ev.index("content_block_start")
        i_stop = ev.index("content_block_stop")
        self.assertTrue(all(i_start < i < i_stop for i, e in enumerate(ev) if e == "content_block_delta"))

    def test_e2_incremental_before_completion(self):
        st = self._stream({**MSG, "stream": True, "_scenario": "text_stream"})
        deltas = [f for f in st.frames if f[1] == "content_block_delta"]
        last = st.frames[-1]
        self.assertGreaterEqual(len(deltas), 5)
        self.assertLess(deltas[0][0], last[0])  # first delta strictly before terminal frame
        texts = "".join(d[2]["delta"]["text"] for d in deltas)
        self.assertIn("incrementally streamed", texts)

    def test_e3_unicode_split_boundaries(self):
        st = self._stream({**MSG, "stream": True, "_scenario": "unicode"})
        deltas = [f[2]["delta"]["text"] for f in st.frames if f[1] == "content_block_delta"]
        self.assertGreaterEqual(len(deltas), 2)
        joined = "".join(deltas)
        self.assertIn("👋", joined)
        self.assertIn("日本語", joined)
        # every frame decoded as strict UTF-8 by the harness; reassembled text matches
        self.assertEqual(joined.count("🚀"), 1)

    def test_e4_tool_stream_with_json_deltas(self):
        st = self._stream({**MSG, "stream": True, "tools": ANTHROPIC_TOOLS, "_scenario": "tool_one"})
        ev = st.events()
        starts = [f for f in st.frames if f[1] == "content_block_start"]
        tool_block = [f for f in starts if f[2]["content_block"]["type"] == "tool_use"][0]
        self.assertEqual(tool_block[2]["content_block"]["name"], "fixture_read")
        json_deltas = [f[2]["delta"]["partial_json"] for f in st.frames
                       if f[1] == "content_block_delta" and f[2]["delta"].get("type") == "input_json_delta"]
        self.assertGreater(len(json_deltas), 3)     # fragmented args
        assembled = json.loads("".join(json_deltas))
        self.assertEqual(assembled["key"], "alpha")
        md = [f for f in st.frames if f[1] == "message_delta"][0]
        self.assertEqual(md[2]["delta"]["stop_reason"], "tool_use")

    def test_e5_long_stream_over_ten_seconds(self):
        t0 = time.monotonic()
        st = self._stream({**MSG, "stream": True, "_scenario": "slow_long"})
        elapsed = time.monotonic() - t0
        self.assertGreater(elapsed, 10.0)
        self.assertEqual(st.events()[-1], "message_stop")
        self.assertGreaterEqual(len([e for e in st.events() if e == "content_block_delta"]), 21)

    def test_e6_quiet_period_with_heartbeats(self):
        st = self._stream({**MSG, "stream": True, "_scenario": "quiet"})
        comments = [f for f in st.frames if f[1] == "comment"]
        ev = st.events()
        self.assertIn("content_block_delta", ev)
        # The scenario holds a ~4.5 s silent gap. Heartbeats must keep the stream
        # alive: no gap between delivered frames may approach the idle window.
        times = [f[0] for f in st.frames]
        gaps = [times[i + 1] - times[i] for i in range(len(times) - 1)]
        self.assertGreater(max(gaps), 0.9)     # a real lull existed
        self.assertLess(max(gaps), 2.5)        # but heartbeats bridged it
        self.assertGreaterEqual(len(comments), 1)

    def test_e7_error_after_start(self):
        st = self._stream({**MSG, "stream": True, "_scenario": "interrupted"})
        ev = st.events()
        self.assertEqual(ev[0], "message_start")
        self.assertIn("error", ev)
        err = [f[2] for f in st.frames if f[1] == "error"][0]
        self.assertEqual(err["type"], "error")
        self.assertIn("mock_stream_interrupted", err["error"]["message"])

    def test_e8_cancel_midstream_graceful_close(self):
        st = SSEStream(self.gw.base + "/v1/messages", {**MSG, "stream": True, "_scenario": "slow_long"},
                       headers={"X-Gateway-Session": "sess_cancel_1"})
        st.read_until(lambda fr: fr[0] == "content_block_delta")
        turn = st.headers.get("X-Gateway-Turn-Id")
        sess = "sess_cancel_1"
        self.assertEqual(st.headers.get("X-Gateway-Session-Id"), sess)
        s, b = http("POST", f"{self.gw.base}/v1/gateway/sessions/{sess}/turns/{turn}/cancel", {})
        self.assertEqual(s, 200)
        st.read_all()
        ev = st.events()
        self.assertEqual(ev[-1], "message_stop")   # protocol-correct close, not a hang
        st.close()

    def test_e9_client_disconnect_releases_turn(self):
        st = SSEStream(self.gw.base + "/v1/messages", {**MSG, "stream": True, "_scenario": "slow_long"},
                       headers={"X-Gateway-Session": "sess_disconnect_1"})
        st.read_until(lambda fr: fr[0] == "content_block_delta")
        st.close()  # abrupt disconnect
        time.sleep(1.5)  # disconnect detection is polled (~1 s latency, documented)
        s, health = http("GET", self.gw.base + "/health")
        self.assertEqual(health["active_turns"], 0)

    def test_e10_session_header_scoping(self):
        st = self._stream({**MSG, "stream": True}, headers={"X-Gateway-Session": "sess_fixed_1"})
        self.assertEqual(st.headers.get("X-Gateway-Session-Id"), "sess_fixed_1")


if __name__ == "__main__":
    unittest.main()
