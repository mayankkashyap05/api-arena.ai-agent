"""Deterministic mock reasoning provider.

This is NOT a model and NOT an Arena agent. It is a fixture that emits
scripted Event sequences for tests. Every tool-call argument includes a
random per-turn nonce so a continuation test cannot pass by returning a
hard-coded expected value.
"""
from __future__ import annotations

import json
import threading
import time
from typing import Iterator

from ..events import (
    MockMarker,
    ResponseCancelled,
    ResponseCompleted,
    ResponseFailed,
    ResponseStarted,
    TextDelta,
    ToolArgumentDelta,
    ToolCallCompleted,
    ToolCallStarted,
    UsageUpdate,
)
from .base import Upstream, UpstreamRequest


def _chars(text: str):
    return list(text)


def _chunks(text: str, size: int = 7):
    for i in range(0, len(text), size):
        yield text[i : i + size]


class MockUpstream(Upstream):
    name = "deterministic-mock"

    def describe(self) -> dict:
        return {
            "adapter": "deterministic-mock",
            "is_mock": True,
            "is_real_model": False,
            "is_arena": False,
            "capabilities": {
                "text": True,
                "streaming": True,
                "tools": True,
                "cancellation": True,
            },
        }

    # ------------------------------------------------------------------
    def produce(self, req: UpstreamRequest) -> Iterator:
        s = req.scenario or "text"
        ev = req.cancel_event
        msg_id = f"msg_mock_{req.turn_id[-8:]}"
        yield MockMarker()
        yield ResponseStarted(model=req.model, message_id=msg_id, turn_id=req.turn_id)

        if s == "error":
            yield ResponseFailed(code="mock_upstream_error", message="scripted upstream failure", retryable=True)
            return

        if s == "quiet":
            yield TextDelta("before the quiet period. ")
            _sleep_interruptible(4.5, ev)
            if ev.is_set():
                yield ResponseCancelled()
                return
            yield TextDelta("after the quiet period.")
            yield UsageUpdate(*_usage(req))
            yield ResponseCompleted(stop_reason="end_turn")
            return

        if s == "slow_long":
            yield TextDelta("tick 0 ")
            for i in range(1, 22):
                _sleep_interruptible(0.5, ev)
                if ev.is_set():
                    yield ResponseCancelled()
                    return
                yield TextDelta(f"tick {i} ")
            yield UsageUpdate(*_usage(req))
            yield ResponseCompleted(stop_reason="end_turn")
            return

        if s == "interrupted":
            yield TextDelta("partial output before the failure. ")
            _sleep_interruptible(0.15, ev)
            yield ResponseFailed(code="mock_stream_interrupted", message="scripted mid-stream failure", retryable=False)
            return

        if s == "unicode":
            payload = "Hej 👋 — 日本語テキスト 🚀 done"
            for piece in _chunks(payload, 3):
                yield TextDelta(piece)
                _sleep_interruptible(0.005, ev)
            yield UsageUpdate(*_usage(req))
            yield ResponseCompleted(stop_reason="end_turn")
            return

        if s == "text_stream":
            for piece in _chunks("This is an incrementally streamed mock answer, delivered in small deltas.", 6):
                yield TextDelta(piece)
                _sleep_interruptible(0.02, ev)
                if ev.is_set():
                    yield ResponseCancelled()
                    return
            yield UsageUpdate(*_usage(req))
            yield ResponseCompleted(stop_reason="end_turn")
            return

        # ---- tool scenarios ------------------------------------------------
        step = len(req.history_tool_results)
        if s == "tool_continue":
            s = "tool_one"   # a continuation resolves to the single-tool flow
        if s in ("tool_one", "tool_multi", "tool_sequential", "invalid_args", "huge_args"):
            if s == "tool_one" and step == 0:
                yield from self._emit_tool(req, "fixture_read", {"key": "alpha", "nonce": req.nonce}, 0, ev=ev)
                yield UsageUpdate(*_usage(req))
                yield ResponseCompleted(stop_reason="tool_use")
                return
            if s == "tool_one" and step >= 1:
                last = req.history_tool_results[-1]
                yield TextDelta(f"Mock continuation after tool result: received value {last.result.get('value')!r} for call {last.call_id}.")
                yield UsageUpdate(*_usage(req))
                yield ResponseCompleted(stop_reason="end_turn")
                return

            if s == "tool_multi" and step == 0:
                yield from self._emit_tool(req, "fixture_read", {"key": "alpha", "nonce": req.nonce}, 0, ev=ev)
                yield from self._emit_tool(req, "fixture_read", {"key": "beta", "nonce": req.nonce}, 1, ev=ev)
                yield UsageUpdate(*_usage(req))
                yield ResponseCompleted(stop_reason="tool_use")
                return
            if s == "tool_multi" and step >= 1:
                parts = ", ".join(f"{r.result.get('value')}" for r in req.history_tool_results)
                yield TextDelta(f"Mock continuation after results: values [{parts}].")
                yield UsageUpdate(*_usage(req))
                yield ResponseCompleted(stop_reason="end_turn")
                return

            if s == "tool_sequential":
                if step == 0:
                    yield from self._emit_tool(req, "fixture_read", {"key": "alpha", "nonce": req.nonce}, 0, ev=ev)
                    yield UsageUpdate(*_usage(req))
                    yield ResponseCompleted(stop_reason="tool_use")
                    return
                if step == 1:
                    first = req.history_tool_results[0]
                    doubled = 2 * int(first.result.get("value", 0))
                    yield from self._emit_tool(req, "fixture_double", {"input": doubled, "nonce": req.nonce}, 0, ev=ev)
                    yield UsageUpdate(*_usage(req))
                    yield ResponseCompleted(stop_reason="tool_use")
                    return
                d = req.history_tool_results[-1].result
                yield TextDelta(f"Sequential chain complete: {d.get('value')} (doubled from the first result).")
                yield UsageUpdate(*_usage(req))
                yield ResponseCompleted(stop_reason="end_turn")
                return

            if s == "huge_args" and step == 0:
                huge = {"key": "k" * 9000, "nonce": req.nonce}  # > max_tool_arg_bytes in tests
                yield from self._emit_tool(req, "fixture_read", huge, 0, ev=ev)
                yield UsageUpdate(*_usage(req))
                yield ResponseCompleted(stop_reason="tool_use")
                return

            if s == "invalid_args" and step == 0:
                yield from self._emit_tool(req, "fixture_read", {"key": 12345, "nonce": req.nonce}, 0, invalid=True, ev=ev)
                yield UsageUpdate(*_usage(req))
                yield ResponseCompleted(stop_reason="tool_use")
                return
            if s == "invalid_args" and step >= 1:
                yield TextDelta("Mock: the client never received invalid arguments to execute.")
                yield UsageUpdate(*_usage(req))
                yield ResponseCompleted(stop_reason="end_turn")
                return

        # default plain text
        yield TextDelta("This is a deterministic mock response. It is not produced by any language model.")
        yield UsageUpdate(*_usage(req))
        yield ResponseCompleted(stop_reason="end_turn")

    # ------------------------------------------------------------------
    def _emit_tool(self, req: UpstreamRequest, name: str, args: dict, index: int, invalid: bool = False, ev=None) -> Iterator:
        if ev is None:
            ev = self._ev(req.turn_id)
        call_id = f"call_mock_{req.nonce[:10]}_{name}_{index}"
        yield ToolCallStarted(index=index, call_id=call_id, name=name)
        payload = json.dumps(args, ensure_ascii=False)
        # deliberately fragment the JSON into small pieces (mid-key boundaries)
        for piece in _chunks(payload, 5):
            _sleep_interruptible(0.004, ev)
            yield ToolArgumentDelta(call_id=call_id, partial_json=piece)
        yield ToolCallCompleted(call_id=call_id, name=name, arguments=args)


def _sleep_interruptible(seconds: float, ev: threading.Event) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if ev.wait(min(0.05, end - time.monotonic())):
            return
        if ev.is_set():
            return


def _usage(req: UpstreamRequest) -> tuple:
    # Mock-specific measurement, explicitly not a tokenizer claim.
    prompt_chars = len(json.dumps([m for m in req.messages])) + len(req.system)
    return (max(1, prompt_chars // 4), 12)
