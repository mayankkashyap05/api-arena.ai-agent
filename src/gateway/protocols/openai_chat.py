"""OpenAI Chat Completions subset (Phase 4A)."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from ..errors import GatewayError
from ..events import (ResponseCancelled, ResponseCompleted, ResponseFailed, ResponseStarted,
                      TextDelta, ToolArgumentDelta, ToolCallCompleted, ToolCallStarted, UsageUpdate)
from ..streaming import encode_data


@dataclass
class ParsedRequest:
    model: str
    system: str
    messages: list
    tools: list
    tool_choice: Optional[dict]
    tool_results: List[dict] = field(default_factory=list)
    stream: bool = False
    scenario: str = ""


def parse(body: dict) -> ParsedRequest:
    if not isinstance(body, dict):
        raise GatewayError("invalid_request", "body must be a JSON object", 400)
    model = body.get("model")
    if not isinstance(model, str) or not model:
        raise GatewayError("invalid_request", "model is required", 400)
    msgs = body.get("messages")
    if not isinstance(msgs, list) or not msgs:
        raise GatewayError("invalid_request", "messages must be a non-empty array", 400)
    tools = body.get("tools") or []
    if not isinstance(tools, list):
        raise GatewayError("invalid_request", "tools must be an array", 400)
    system = "\n".join(m.get("content", "") for m in msgs
                       if m.get("role") == "system" and isinstance(m.get("content"), str))
    results = [{"tool_use_id": m.get("tool_call_id"), "content": m.get("content", ""),
                "is_error": bool(m.get("is_error", False))}
               for m in msgs if m.get("role") == "tool"]
    return ParsedRequest(model=model, system=system, messages=msgs, tools=tools,
                         tool_choice=body.get("tool_choice"), tool_results=results,
                         stream=bool(body.get("stream")), scenario=body.get("_scenario") or "")


def _base(cid, model):
    return {"id": cid, "object": "chat.completion.chunk", "created": int(time.time()), "model": model}


class FrameEncoder:
    def __init__(self, model: str, completion_id: str) -> None:
        self.model, self.cid = model, completion_id
        self._idx: Dict[str, int] = {}
        self._n = 0
        self._usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

    def _chunk(self, delta=None, finish=None):
        d = _base(self.cid, self.model)
        d["choices"] = [{"index": 0, "delta": delta or {}, "finish_reason": finish}]
        return encode_data(d)

    def __call__(self, events, on_tool_use=None):
        finish = "stop"
        for ev in events:
            if isinstance(ev, ResponseStarted):
                yield self._chunk({"role": "assistant", "content": ""})
            elif isinstance(ev, TextDelta):
                yield self._chunk({"content": ev.text})
            elif isinstance(ev, ToolCallStarted):
                i = self._n
                self._n += 1
                self._idx[ev.call_id] = i
                yield self._chunk({"tool_calls": [{"index": i, "id": ev.call_id, "type": "function",
                                                   "function": {"name": ev.name, "arguments": ""}}]})
            elif isinstance(ev, ToolArgumentDelta):
                i = self._idx.get(ev.call_id, 0)
                yield self._chunk({"tool_calls": [{"index": i, "function": {"arguments": ev.partial_json}}]})
            elif isinstance(ev, ToolCallCompleted):
                finish = "tool_calls"
                if on_tool_use:
                    on_tool_use(ev)
            elif isinstance(ev, UsageUpdate):
                self._usage = {"prompt_tokens": ev.input_tokens, "completion_tokens": ev.output_tokens,
                               "total_tokens": ev.input_tokens + ev.output_tokens}
            elif isinstance(ev, ResponseCompleted):
                finish = "tool_calls" if ev.stop_reason == "tool_use" else "stop"
            elif isinstance(ev, ResponseFailed):
                yield encode_data({"error": {"message": f"{ev.code}: {ev.message}",
                                             "type": "api_error", "code": ev.code}})
                return
            elif isinstance(ev, ResponseCancelled):
                yield self._chunk({}, "stop")
                d = _base(self.cid, self.model)
                d["choices"] = []
                d["usage"] = self._usage
                yield encode_data(d)
                yield b"data: [DONE]\n\n"
                return
        yield self._chunk({}, finish)
        d = _base(self.cid, self.model)
        d["choices"] = []
        d["usage"] = self._usage
        yield encode_data(d)
        yield b"data: [DONE]\n\n"

    @staticmethod
    def failure_frame(message: str):
        yield encode_data({"error": {"message": message, "type": "api_error", "code": "upstream_error"}})


def nonstream(events, model, completion_id, on_tool_use=None) -> dict:
    parts: List[str] = []
    calls: List[dict] = []
    finish, usage = "stop", {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    for ev in events:
        if isinstance(ev, TextDelta):
            parts.append(ev.text)
        elif isinstance(ev, ToolCallStarted):
            calls.append({"id": ev.call_id, "type": "function",
                          "function": {"name": ev.name, "arguments": ""}})
        elif isinstance(ev, ToolCallCompleted):
            finish = "tool_calls"
            for c in calls:
                if c["id"] == ev.call_id:
                    c["function"]["arguments"] = json.dumps(ev.arguments, ensure_ascii=False)
            if on_tool_use:
                on_tool_use(ev)
        elif isinstance(ev, UsageUpdate):
            usage = {"prompt_tokens": ev.input_tokens, "completion_tokens": ev.output_tokens,
                     "total_tokens": ev.input_tokens + ev.output_tokens}
        elif isinstance(ev, ResponseCompleted):
            finish = "tool_calls" if ev.stop_reason == "tool_use" else "stop"
        elif isinstance(ev, ResponseFailed):
            raise GatewayError(ev.code, ev.message, 502, retryable=ev.retryable, error_class="api_error")
        elif isinstance(ev, ResponseCancelled):
            raise GatewayError("cancelled", "turn cancelled", 409)
    msg = {"role": "assistant", "content": "".join(parts) or None}
    if calls:
        msg["tool_calls"] = calls
    return {"id": completion_id, "object": "chat.completion", "created": int(time.time()),
            "model": model, "choices": [{"index": 0, "message": msg, "finish_reason": finish,
                                         "logprobs": None}], "usage": usage}
