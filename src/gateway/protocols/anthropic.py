"""Anthropic Messages protocol (Phase 4A).

FrameEncoder produces (event_name, bytes) frames for streaming; nonstream()
collects a Message. Both accept `on_tool_use` so the server can register
*validated* calls for correlation only when they become actionable.
"""
from __future__ import annotations

import json
from hashlib import sha256
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from ..errors import GatewayError
from ..events import (ResponseCancelled, ResponseCompleted, ResponseFailed, ResponseStarted,
                      TextDelta, ToolArgumentDelta, ToolCallCompleted, ToolCallStarted, UsageUpdate)
from ..streaming import encode_sse

STOP_MAP = {"end_turn": "end_turn", "tool_use": "tool_use"}


@dataclass
class ParsedRequest:
    model: str
    system: str
    messages: list
    tools: list
    tool_choice: Optional[dict]
    tool_results: List[dict] = field(default_factory=list)
    max_tokens: Optional[int] = None
    stream: bool = False
    scenario: str = ""


def _flatten_system(system) -> str:
    if system is None:
        return ""
    if isinstance(system, str):
        return system
    if isinstance(system, list):
        return "\n".join(b.get("text", "") for b in system if isinstance(b, dict) and b.get("type") == "text")
    raise GatewayError("invalid_system", "system must be a string or list of text blocks", 400)


def parse(body: dict) -> ParsedRequest:
    if not isinstance(body, dict):
        raise GatewayError("invalid_request", "body must be a JSON object", 400)
    model = body.get("model")
    if not isinstance(model, str) or not model:
        raise GatewayError("invalid_request", "model is required", 400)
    messages = body.get("messages")
    if not isinstance(messages, list) or not messages:
        raise GatewayError("invalid_request", "messages must be a non-empty array", 400)
    tools = body.get("tools") or []
    if not isinstance(tools, list):
        raise GatewayError("invalid_request", "tools must be an array", 400)
    results = []
    for m in messages:
        if not isinstance(m, dict):
            raise GatewayError("invalid_request", "messages must contain objects", 400)
        c = m.get("content")
        if isinstance(c, list):
            for b in c:
                if isinstance(b, dict) and b.get("type") == "tool_result":
                    results.append(b)
    mt = body.get("max_tokens")
    if mt is not None and (not isinstance(mt, int) or mt <= 0):
        raise GatewayError("invalid_request", "max_tokens must be a positive integer", 400)
    return ParsedRequest(model=model, system=_flatten_system(body.get("system")), messages=messages,
                         tools=tools, tool_choice=body.get("tool_choice"), tool_results=results,
                         max_tokens=mt, stream=bool(body.get("stream")), scenario=body.get("_scenario") or "")


def transcript_context(messages):
    """Return the full prefix digest plus evidence for each submitted result."""
    history = sha256()
    calls = {}
    evidence = []
    for message in messages:
        role = message.get("role")
        content = message.get("content")
        if isinstance(content, str):
            content = [{"type": "text", "text": content}]
        if isinstance(content, list):
            for block in content:
                if not isinstance(block, dict):
                    continue
                if role == "assistant" and block.get("type") == "tool_use":
                    call_id = block.get("id")
                    if isinstance(call_id, str):
                        if call_id in calls:
                            raise GatewayError("duplicate_call_id", "repeated tool_use id in transcript", 400)
                        calls[call_id] = (history.hexdigest(), block.get("name"), block.get("input"))
                if block.get("type") == "tool_result":
                    call_id = block.get("tool_use_id")
                    evidence.append(calls.get(call_id) if role == "user" and isinstance(call_id, str) else None)
            content = [
                {k: v for k, v in block.items() if k != "cache_control"}
                if isinstance(block, dict) else block
                for block in content
            ]
        item = json.dumps([role, content], sort_keys=True, separators=(",", ":")).encode()
        history.update(item + b"\n")
    return history.hexdigest(), evidence


class FrameEncoder:
    def __init__(self, model: str, message_id: str) -> None:
        self.model = model
        self.message_id = message_id
        self._block = -1
        self._open = None
        self._tool_blocks: Dict[str, int] = {}
        self._usage = {"input_tokens": 0, "output_tokens": 0}
        self._out = 0

    def __call__(self, events, on_tool_use=None):
        yield from self._run(events, on_tool_use)

    def _run(self, events, on_tool_use):
        stop = "end_turn"
        for ev in events:
            if isinstance(ev, ResponseStarted):
                yield encode_sse("message_start", {
                    "type": "message_start",
                    "message": {"id": self.message_id, "type": "message", "role": "assistant",
                                "model": self.model, "content": [], "stop_reason": None,
                                "stop_sequence": None,
                                "usage": {"input_tokens": 0, "output_tokens": 0}}})
            elif isinstance(ev, TextDelta):
                if self._open != "text":
                    yield from self._close_block()
                    self._block += 1
                    self._open = "text"
                    yield encode_sse("content_block_start", {
                        "type": "content_block_start", "index": self._block,
                        "content_block": {"type": "text", "text": ""}})
                yield encode_sse("content_block_delta", {
                    "type": "content_block_delta", "index": self._block,
                    "delta": {"type": "text_delta", "text": ev.text}})
                self._out += max(1, len(ev.text) // 4)
            elif isinstance(ev, ToolCallStarted):
                yield from self._close_block()
                self._block += 1
                self._tool_blocks[ev.call_id] = self._block
                self._open = "tool"
                yield encode_sse("content_block_start", {
                    "type": "content_block_start", "index": self._block,
                    "content_block": {"type": "tool_use", "id": ev.call_id, "name": ev.name, "input": {}}})
            elif isinstance(ev, ToolArgumentDelta):
                idx = self._tool_blocks.get(ev.call_id, self._block)
                yield encode_sse("content_block_delta", {
                    "type": "content_block_delta", "index": idx,
                    "delta": {"type": "input_json_delta", "partial_json": ev.partial_json}})
            elif isinstance(ev, ToolCallCompleted):
                yield from self._close_block()
                if on_tool_use:
                    on_tool_use(ev)
            elif isinstance(ev, UsageUpdate):
                self._usage = {"input_tokens": ev.input_tokens, "output_tokens": ev.output_tokens}
            elif isinstance(ev, ResponseCompleted):
                stop = ev.stop_reason
            elif isinstance(ev, ResponseFailed):
                yield from self._close_block()
                yield encode_sse("error", {"type": "error",
                                           "error": {"type": "api_error",
                                                     "message": f"{ev.code}: {ev.message}"}})
                return
            elif isinstance(ev, ResponseCancelled):
                yield from self._close_block()
                yield self._message_delta("end_turn")
                yield encode_sse("message_stop", {"type": "message_stop"})
                return
        yield from self._close_block()
        yield self._message_delta(STOP_MAP.get(stop, "end_turn"))
        yield encode_sse("message_stop", {"type": "message_stop"})

    def _close_block(self):
        if self._open is not None:
            idx = self._block
            self._open = None
            return [encode_sse("content_block_stop", {"type": "content_block_stop", "index": idx})]
        return []

    def _message_delta(self, stop_reason):
        return encode_sse("message_delta", {
            "type": "message_delta",
            "delta": {"stop_reason": stop_reason, "stop_sequence": None},
            "usage": {"output_tokens": self._usage["output_tokens"] or self._out}})

    @staticmethod
    def failure_frame(message: str):
        yield encode_sse("error", {"type": "error", "error": {"type": "api_error", "message": message}})


def nonstream(events, model, message_id, on_tool_use=None) -> dict:
    content, text_buf, usage, stop = [], [], {"input_tokens": 0, "output_tokens": 0}, "end_turn"

    def flush():
        if text_buf:
            content.append({"type": "text", "text": "".join(text_buf)})
            text_buf.clear()

    for ev in events:
        if isinstance(ev, TextDelta):
            text_buf.append(ev.text)
        elif isinstance(ev, ToolCallCompleted):
            flush()
            content.append({"type": "tool_use", "id": ev.call_id, "name": ev.name, "input": ev.arguments})
            if on_tool_use:
                on_tool_use(ev)
        elif isinstance(ev, UsageUpdate):
            usage = {"input_tokens": ev.input_tokens, "output_tokens": ev.output_tokens}
        elif isinstance(ev, ResponseCompleted):
            stop = ev.stop_reason
        elif isinstance(ev, ResponseFailed):
            raise GatewayError(ev.code, ev.message, 502, retryable=ev.retryable, error_class="api_error")
        elif isinstance(ev, ResponseCancelled):
            raise GatewayError("cancelled", "turn cancelled", 409)
    flush()
    if stop == "tool_use" and not any(c["type"] == "tool_use" for c in content):
        stop = "end_turn"
    return {"id": message_id, "type": "message", "role": "assistant", "model": model,
            "content": content, "stop_reason": STOP_MAP.get(stop, "end_turn"),
            "stop_sequence": None, "usage": usage}


def count_tokens_estimate(body: dict) -> int:
    chars = len(json.dumps(body.get("messages", []))) + len(_flatten_system(body.get("system")))
    return max(1, chars // 4)
