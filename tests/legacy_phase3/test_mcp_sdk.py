"""Group O: MCP stdio interoperability. Group P: Claude Code CLI (NOT_TESTED
here - no CLI installed). SDK conformance: official anthropic + openai SDKs
pointed exclusively at the loopback gateway."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

from tests.harness import ROOT, Running, http


class TestMCP(unittest.TestCase):
    def _session(self, messages):
        """Run one MCP stdio session, feeding newline-delimited JSON-RPC."""
        env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
        p = subprocess.run(
            [sys.executable, "-m", "gateway.mcp.server"],
            input="\n".join(json.dumps(m) for m in messages) + "\n",
            capture_output=True, text=True, timeout=15, env=env, cwd=ROOT)
        out = [json.loads(l) for l in p.stdout.splitlines() if l.strip()]
        return p, out

    def test_o1_lifecycle(self):
        p, out = self._session([
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "fixture_value", "arguments": {"key": "answer"}}},
            {"jsonrpc": "2.0", "id": 4, "method": "shutdown"},
        ])
        self.assertEqual(out[0]["result"]["protocolVersion"], "2025-06-18")
        tools = out[1]["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["fixture_value"])
        self.assertEqual(tools[0]["inputSchema"]["properties"]["key"]["enum"], ["answer", "zero"])
        call = out[2]["result"]
        self.assertFalse(call["isError"])
        self.assertIn("42", call["content"][0]["text"])
        self.assertEqual(out[3]["id"], 4)
        self.assertEqual(out[3]["result"], {})
        self.assertEqual(p.returncode, 0)

    def test_o2_tool_error_result(self):
        p, out = self._session([
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
             "params": {"name": "fixture_value", "arguments": {"key": "nope"}}},
        ])
        self.assertTrue(out[1]["result"]["isError"])

    def test_o3_unknown_method_and_tool(self):
        p, out = self._session([
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "resources/read", "params": {}},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "ghost"}},
        ])
        self.assertEqual(out[1]["error"]["code"], -32601)
        self.assertEqual(out[2]["error"]["code"], -32602)

    def test_o4_parse_error_then_recover(self):
        env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
        payload = 'not json\n{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}\n'
        p = subprocess.run([sys.executable, "-m", "gateway.mcp.server"], input=payload,
                           capture_output=True, text=True, timeout=10, env=env, cwd=ROOT)
        out = [json.loads(l) for l in p.stdout.splitlines() if l.strip()]
        self.assertEqual(out[0]["error"]["code"], -32700)
        self.assertIn("protocolVersion", out[1]["result"])


class TestSDKConformance(unittest.TestCase):
    """Official SDKs (dev-only deps) pointed exclusively at the loopback gateway."""

    @classmethod
    def setUpClass(cls):
        cls.gw = Running()

    @classmethod
    def tearDownClass(cls):
        cls.gw.stop()

    def test_p_anthropic_sdk_text(self):
        import anthropic
        client = anthropic.Anthropic(api_key="gtw_test_token_do_not_use_in_prod", base_url=self.gw.base)
        msg = client.messages.create(model="mock-claude-model", max_tokens=64,
                                     messages=[{"role": "user", "content": "hello"}])
        self.assertEqual(msg.type, "message")
        self.assertEqual(msg.content[0].type, "text")

    def test_p_anthropic_sdk_streaming(self):
        import anthropic
        client = anthropic.Anthropic(api_key="gtw_test_token_do_not_use_in_prod", base_url=self.gw.base)
        with client.messages.stream(model="mock-claude-model", max_tokens=64,
                                    messages=[{"role": "user", "content": "hello"}],
                                    extra_headers={"x-mock-scenario": "text_stream"}) as stream:
            text = "".join(stream.text_stream)
        self.assertIn("incrementally", text)

    def test_p_anthropic_sdk_tool_use(self):
        import anthropic
        from fixtures.tools import ANTHROPIC_TOOLS
        client = anthropic.Anthropic(api_key="gtw_test_token_do_not_use_in_prod", base_url=self.gw.base)
        msg = client.messages.create(
            model="mock-claude-model", max_tokens=128, tools=ANTHROPIC_TOOLS,
            messages=[{"role": "user", "content": "go"}],
            extra_headers={"x-mock-scenario": "tool_one", "x-gateway-session": "sess_sdk1"})
        tool_blocks = [b for b in msg.content if b.type == "tool_use"]
        self.assertEqual(len(tool_blocks), 1)
        self.assertEqual(tool_blocks[0].name, "fixture_read")

    def test_p_openai_sdk_chat(self):
        import openai
        client = openai.OpenAI(api_key="gtw_test_token_do_not_use_in_prod", base_url=self.gw.base + "/v1")
        r = client.chat.completions.create(model="mock-gpt-model",
                                           messages=[{"role": "user", "content": "hi"}])
        self.assertEqual(r.object, "chat.completion")

    def test_p_openai_sdk_responses(self):
        import openai
        client = openai.OpenAI(api_key="gtw_test_token_do_not_use_in_prod", base_url=self.gw.base + "/v1")
        r = client.responses.create(model="mock-gpt-model", input="hi")
        self.assertEqual(r.object, "response")
        self.assertEqual(r.output[0].type, "message")

    def test_p_openai_sdk_streaming(self):
        import openai
        client = openai.OpenAI(api_key="gtw_test_token_do_not_use_in_prod", base_url=self.gw.base + "/v1")
        chunks = []
        stream = client.chat.completions.create(
            model="mock-gpt-model", stream=True,
            messages=[{"role": "user", "content": "hi"}],
            extra_headers={"x-mock-scenario": "text_stream"})
        for c in stream:
            chunks.append(c)
        text = "".join(c.choices[0].delta.content or "" for c in chunks if c.choices)
        self.assertIn("incrementally", text)


if __name__ == "__main__":
    unittest.main()
