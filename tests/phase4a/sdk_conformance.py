"""Group B: official SDK client conformance.

Requires the `anthropic` and `openai` pip packages (checked at import time;
the runner records a SKIP with reason if they are missing — never a silent pass).
"""
from __future__ import annotations

import json
import unittest

from tests.groups import has_module

HAVE_ANTHROPIC = has_module("anthropic")
HAVE_OPENAI = has_module("openai")

from .base import READ_TOOL, TOKEN, run_gateway, stop_gateway  # noqa: E402


@unittest.skipUnless(HAVE_ANTHROPIC, "SKIP: anthropic pip package not installed (pip install anthropic)")
class AnthropicSDK(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw, cls.base = run_gateway("lab")
        import anthropic
        cls.client = anthropic.Anthropic(api_key=TOKEN, base_url=cls.base)
        cls.sdk_version = getattr(anthropic, "__version__", "unknown")

    @classmethod
    def tearDownClass(cls):
        stop_gateway(cls.gw)

    def test_plain_message(self):
        msg = self.client.messages.create(model="lab-mock-claude", max_tokens=64,
                                          messages=[{"role": "user", "content": "hello"}])
        self.assertEqual(msg.type, "message")
        self.assertTrue(any(b.type == "text" for b in msg.content))

    def test_streaming_messages(self):
        events = []
        with self.client.messages.stream(model="lab-mock-claude", max_tokens=64,
                                         messages=[{"role": "user", "content": "stream please"}]) as s:
            for ev in s:
                events.append(ev.type)
            final = s.get_final_message()
        self.assertIn("message_start", events)
        self.assertEqual(final.stop_reason, "end_turn")

    def test_tool_use_roundtrip(self):
        msg = self.client.messages.create(
            model="lab-mock-claude", max_tokens=64,
            tools=[{"name": READ_TOOL["name"], "description": READ_TOOL["description"],
                    "input_schema": READ_TOOL["input_schema"]}],
            messages=[{"role": "user", "content": "read the file"}])
        tu = [b for b in msg.content if b.type == "tool_use"][0]
        self.assertEqual(tu.name, "Read")
        follow = self.client.messages.create(
            model="lab-mock-claude", max_tokens=64, tools=[
                {"name": READ_TOOL["name"], "description": READ_TOOL["description"],
                 "input_schema": READ_TOOL["input_schema"]}],
            messages=[
                {"role": "user", "content": "read the file"},
                {"role": "assistant", "content": [tu.model_dump()]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": tu.id,
                                              "content": json.dumps({"nonce": tu.input.get("nonce"),
                                                                     "value": 9})}]}])
        text = "".join(b.text for b in follow.content if b.type == "text")
        self.assertIn("CC-04", text)

    def test_count_tokens(self):
        r = self.client.messages.count_tokens(model="lab-mock-claude",
                                              messages=[{"role": "user", "content": "hello world"}])
        self.assertGreater(r.input_tokens, 0)

    def test_error_raised_for_bad_request(self):
        import anthropic
        with self.assertRaises(anthropic.BadRequestError):
            self.client.messages.create(model="lab-mock-claude", max_tokens=8, messages=[])


@unittest.skipUnless(HAVE_OPENAI, "SKIP: openai pip package not installed (pip install openai)")
class OpenAISDK(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw, cls.base = run_gateway("lab")
        import openai
        cls.client = openai.OpenAI(api_key=TOKEN, base_url=cls.base + "/v1")

    @classmethod
    def tearDownClass(cls):
        stop_gateway(cls.gw)

    def test_chat_completion(self):
        r = self.client.chat.completions.create(model="lab-mock-claude",
                                                messages=[{"role": "user", "content": "hi"}])
        self.assertTrue(r.choices[0].message.content)

    def test_chat_stream(self):
        chunks = list(self.client.chat.completions.create(
            model="lab-mock-claude", stream=True,
            messages=[{"role": "user", "content": "stream"}], timeout=30))
        self.assertTrue(chunks)

    def test_responses_api(self):
        r = self.client.responses.create(model="lab-mock-claude", input="hi")
        self.assertEqual(r.status, "completed")

    def test_responses_stream(self):
        events = []
        with self.client.responses.create(model="lab-mock-claude", input="stream", stream=True) as s:
            for ev in s:
                events.append(ev.type)
        self.assertIn("response.completed", events)


class WorkerAnthropicSDK(AnthropicSDK):
    @classmethod
    def setUpClass(cls):
        cls.gw, cls.base = run_gateway("worker")
        import anthropic
        cls.client = anthropic.Anthropic(api_key=TOKEN, base_url=cls.base)


class WorkerOpenAISDK(OpenAISDK):
    @classmethod
    def setUpClass(cls):
        cls.gw, cls.base = run_gateway("worker")
        import openai
        cls.client = openai.OpenAI(api_key=TOKEN, base_url=cls.base + "/v1")


if __name__ == "__main__":
    unittest.main()
