"""OpenAI Responses subset (Phase 4A) — separate protocol, typed events."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from ..errors import GatewayError
from ..events import (ResponseCancelled, ResponseCompleted, ResponseFailed, ResponseStarted,
                      TextDelta, ToolArgumentDelta, ToolCallCompleted, ToolCallStarted, UsageUpdate)
from ..streaming import encode_data

UNSUPPORTED_TOOL_TYPES = {"web_search", "file_search", "code_interpreter", "computer_use",
                          "image_generation", "mcp"}
ALLOWED_PARAMS = {"input", "model", "instructions", "tools", "tool_choice", "parallel_tool_calls",
                  "stream", "response_format", "reasoning", "text", "temperature", "top_p",
                  "max_output_tokens", "metadata", "store", "truncation", "user", "include", "_scenario"}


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
    if body.get("background") is True:
        raise GatewayError("unsupported_feature", "background mode is not implemented", 400)
    if body.get("previous_response_id"):
        raise GatewayError("unsupported_feature",
                           "previous_response_id is not implemented; send full input", 400)
    model = body.get("model")
    if not isinstance(model, str) or not model:
        raise GatewayError("invalid_request", "model is required", 400)
    tools = body.get("tools") or []
    for t in tools:
        if isinstance(t, dict) and t.get("type") in UNSUPPORTED_TOOL_TYPES:
            raise GatewayError("unsupported_feature",
                               f"built-in server tool {t.get('type')!r} is not implemented", 400)
    for k in body:
        if k not in ALLOWED_PARAMS:
            raise GatewayError("unsupported_parameter", f"parameter {k!r} is not supported", 400)
    inp = body.get("input")
    if inp is None:
        raise GatewayError("invalid_request", "input is required", 400)
    instr = body.get("instructions") or ""
    if isinstance(instr, list):
        instr = " ".join(i.get("text", "") for i in instr if isinstance(i, dict))
    msgs, results = [], []
    if isinstance(inp, str):
        msgs.append({"role": "user", "content": inp})
    elif isinstance(inp, list):
        for item in inp:
            if not isinstance(item, dict):
                raise GatewayError("invalid_request", "input items must be objects", 400)
            if item.get("type") == "function_call":
                try:
                    arguments = json.loads(item.get("arguments", "{}"))
                except (ValueError, TypeError):
                    raise GatewayError("invalid_request", "function_call arguments must be JSON", 400)
                if not isinstance(arguments, dict) or not isinstance(item.get("call_id"), str):
                    raise GatewayError("invalid_request", "invalid function_call history", 400)
                msgs.append({"role": "assistant", "content": [{"type": "tool_use",
                             "id": item["call_id"], "name": item.get("name", ""), "input": arguments}]})
            elif item.get("type") == "function_call_output":
                results.append({"tool_use_id": item.get("call_id"), "content": item.get("output", ""),
                                "is_error": bool(item.get("is_error", False))})
                msgs.append({"role": "user", "content": [{"type": "tool_result",
                             "tool_use_id": item.get("call_id"), "content": item.get("output", ""),
                             "is_error": bool(item.get("is_error", False))}]})
            elif item.get("type") == "message" or "role" in item:
                c = item.get("content")
                if isinstance(c, list):
                    c = "".join(p.get("text", "") for p in c if isinstance(p, dict))
                msgs.append({"role": item.get("role", "user"), "content": c or ""})
    else:
        raise GatewayError("invalid_request", "input must be a string or item list", 400)
    return ParsedRequest(model=model, system=instr, messages=msgs, tools=tools,
                         tool_choice=body.get("tool_choice"), tool_results=results,
                         stream=bool(body.get("stream")), scenario=body.get("_scenario") or "")


def _resp(response_id, model, status, output=None, usage=None, error=None):
    o = {"id": response_id, "object": "response", "created_at": int(time.time()), "status": status,
         "model": model, "output": output or [], "parallel_tool_calls": True, "tool_choice": "auto",
         "tools": [], "error": error}
    if usage:
        o["usage"] = usage
    return o


class FrameEncoder:
    def __init__(self, model: str, response_id: str, output_message_id: str) -> None:
        self.model, self.rid, self.omid = model, response_id, output_message_id
        self._seq = 0
        self._item_open = False
        self._out_index = 0
        self._fc: Dict[str, dict] = {}
        self._text: List[str] = []
        self._usage = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
        self._final: List[dict] = []

    def _ev(self, name, **payload):
        self._seq += 1
        d = {"type": name, "sequence_number": self._seq}
        d.update(payload)
        return encode_data(d)

    def _close_text(self):
        if not self._item_open:
            return
        text = "".join(self._text)
        yield self._ev("response.output_text.done", item_id=self.omid, output_index=self._out_index,
                       content_index=0, text=text)
        yield self._ev("response.content_part.done", item_id=self.omid, output_index=self._out_index,
                       content_index=0, part={"type": "output_text", "text": text, "annotations": []})
        item = {"id": self.omid, "type": "message", "status": "completed", "role": "assistant",
                "content": [{"type": "output_text", "text": text, "annotations": []}]}
        yield self._ev("response.output_item.done", output_index=self._out_index, item=item)
        self._final.append(item)
        self._out_index += 1
        self._item_open = False
        self._text = []

    def __call__(self, events, on_tool_use=None):
        yield self._ev("response.created", response=_resp(self.rid, self.model, "in_progress"))
        yield self._ev("response.in_progress", response=_resp(self.rid, self.model, "in_progress"))
        for ev in events:
            if isinstance(ev, TextDelta):
                if not self._item_open:
                    self._item_open = True
                    yield self._ev("response.output_item.added", output_index=self._out_index,
                                   item={"id": self.omid, "type": "message", "status": "in_progress",
                                         "role": "assistant", "content": []})
                    yield self._ev("response.content_part.added", item_id=self.omid,
                                   output_index=self._out_index, content_index=0,
                                   part={"type": "output_text", "text": "", "annotations": []})
                self._text.append(ev.text)
                yield self._ev("response.output_text.delta", item_id=self.omid,
                               output_index=self._out_index, content_index=0, delta=ev.text)
            elif isinstance(ev, ToolCallStarted):
                yield from self._close_text()
                item = {"id": f"fc_{ev.call_id[-12:]}", "type": "function_call",
                        "status": "in_progress", "call_id": ev.call_id, "name": ev.name, "arguments": ""}
                self._fc[ev.call_id] = {"item": item, "index": self._out_index}
                yield self._ev("response.output_item.added", output_index=self._out_index, item=item)
            elif isinstance(ev, ToolArgumentDelta):
                slot = self._fc.get(ev.call_id)
                if slot:
                    slot["item"]["arguments"] += ev.partial_json
                    yield self._ev("response.function_call_arguments.delta", item_id=slot["item"]["id"],
                                   output_index=slot["index"], delta=ev.partial_json)
            elif isinstance(ev, ToolCallCompleted):
                slot = self._fc.get(ev.call_id)
                if slot:
                    yield self._ev("response.function_call_arguments.done", item_id=slot["item"]["id"],
                                   output_index=slot["index"],
                                   arguments=json.dumps(ev.arguments, ensure_ascii=False))
                    slot["item"]["status"] = "completed"
                    yield self._ev("response.output_item.done", output_index=slot["index"], item=slot["item"])
                    self._final.append(slot["item"])
                    self._out_index += 1
                if on_tool_use:
                    on_tool_use(ev)
            elif isinstance(ev, UsageUpdate):
                self._usage = {"input_tokens": ev.input_tokens, "output_tokens": ev.output_tokens,
                               "total_tokens": ev.input_tokens + ev.output_tokens}
            elif isinstance(ev, ResponseFailed):
                yield from self._close_text()
                yield self._ev("response.failed", response=_resp(self.rid, self.model, "failed",
                                                                 error={"code": ev.code, "message": ev.message}))
                return
            elif isinstance(ev, ResponseCancelled):
                yield from self._close_text()
                yield self._ev("response.completed", response=_resp(self.rid, self.model, "cancelled",
                                                                    output=self._final))
                return
        yield from self._close_text()
        yield self._ev("response.completed", response=_resp(self.rid, self.model, "completed",
                                                            output=self._final, usage=self._usage))

    @staticmethod
    def failure_frame(message: str):
        yield encode_data({"type": "response.failed",
                           "response": {"object": "response", "status": "failed",
                                        "error": {"code": "upstream_error", "message": message}}})


def nonstream(events, model, response_id, output_message_id, on_tool_use=None) -> dict:
    text: List[str] = []
    calls: Dict[str, dict] = {}
    usage = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
    for ev in events:
        if isinstance(ev, TextDelta):
            text.append(ev.text)
        elif isinstance(ev, ToolCallStarted):
            calls[ev.call_id] = {"id": f"fc_{ev.call_id[-12:]}", "type": "function_call",
                                 "status": "completed", "call_id": ev.call_id, "name": ev.name,
                                 "arguments": ""}
        elif isinstance(ev, ToolCallCompleted):
            if ev.call_id in calls:
                calls[ev.call_id]["arguments"] = json.dumps(ev.arguments, ensure_ascii=False)
            if on_tool_use:
                on_tool_use(ev)
        elif isinstance(ev, UsageUpdate):
            usage = {"input_tokens": ev.input_tokens, "output_tokens": ev.output_tokens,
                     "total_tokens": ev.input_tokens + ev.output_tokens}
        elif isinstance(ev, ResponseFailed):
            raise GatewayError(ev.code, ev.message, 502, retryable=ev.retryable, error_class="api_error")
        elif isinstance(ev, ResponseCancelled):
            raise GatewayError("cancelled", "turn cancelled", 409)
    output = []
    if text:
        output.append({"id": output_message_id, "type": "message", "status": "completed",
                       "role": "assistant",
                       "content": [{"type": "output_text", "text": "".join(text), "annotations": []}]})
    output.extend(calls.values())
    return _resp(response_id, model, "completed", output=output, usage=usage)
