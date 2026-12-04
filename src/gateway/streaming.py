"""Protocol-neutral streaming engine (Phase 4A).

Design:
* Text deltas always pass through immediately (incremental text is a hard
  requirement for Claude Code; buffering would stall it).
* Tool calls are **gated**: start/argument-delta events are buffered per call
  until the call completes, then validated against the client-declared schema.
  A valid call is re-emitted (start -> deltas -> completed) so the protocol
  encoder can render it; an invalid call is converted into a failure and never
  becomes actionable (Issue D).
* Bounded buffering: at most `max_buffer_bytes` of pending tool arguments;
  exceeding it fails the stream rather than growing without bound.
"""
from __future__ import annotations

import json
import threading
import time
from collections import deque
from typing import Callable, Dict, Iterator, List, Optional, Tuple

from .events import (
    ResponseFailed, ToolArgumentDelta, ToolCallCompleted, ToolCallStarted,
)


class BoundedQueue:
    def __init__(self, maxsize: int = 64) -> None:
        self.maxsize = maxsize
        self._q: deque = deque()
        self._cv = threading.Condition()
        self._closed = False
        self._cancelled = threading.Event()

    def put(self, item, timeout: float = 30.0) -> bool:
        end = time.monotonic() + timeout
        with self._cv:
            while len(self._q) >= self.maxsize and not self._closed and not self._cancelled.is_set():
                remaining = end - time.monotonic()
                if remaining <= 0:
                    return False
                self._cv.wait(min(remaining, 0.1))
            if self._closed or self._cancelled.is_set():
                return False
            self._q.append(item)
            self._cv.notify_all()
            return True

    def get(self, timeout: float = 0.2):
        """Return an item, or None on idle timeout. `None` never means end-of-stream:
        termination is signalled by the END sentinel the producer force-puts."""
        end = time.monotonic() + timeout
        with self._cv:
            while not self._q:
                if self._closed:
                    return None
                remaining = end - time.monotonic()
                if remaining <= 0:
                    return None
                self._cv.wait(min(remaining, 0.05))
            return self._q.popleft()

    def force_put(self, item) -> None:
        """Enqueue regardless of cancelled/closed state — termination frames only."""
        with self._cv:
            self._q.append(item)
            self._cv.notify_all()

    def qsize(self) -> int:
        with self._cv:
            return len(self._q)

    @property
    def cancelled(self) -> bool:
        return self._cancelled.is_set()

    def close(self) -> None:
        with self._cv:
            self._closed = True
            self._cv.notify_all()

    def cancel(self) -> None:
        with self._cv:
            self._cancelled.set()
            self._cv.notify_all()

    @property
    def closed(self) -> bool:
        return self._closed


def encode_sse(event: str, data: dict) -> bytes:
    parts = []
    if event:
        parts.append(f"event: {event}")
    parts.append("data: " + json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    return ("\n".join(parts) + "\n\n").encode()


def encode_data(data: dict) -> bytes:
    return ("data: " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n\n").encode()


def ping_frame() -> bytes:
    """Named SSE ping event (Anthropic emits `event: ping`); not just a comment."""
    return encode_sse("ping", {"type": "ping"})


class GatedToolStream:
    """Wrap an upstream event iterator with validated tool gating.

    `validate(name, args) -> (ok, failures)`

    Behaviour:
      * ToolCallStarted / ToolArgumentDelta are buffered per call id.
      * On ToolCallCompleted: validate. If valid, re-emit start, deltas, completed.
        If invalid, stop the stream with ResponseFailed(code="invalid_tool_arguments").
      * Non-tool events are yielded unchanged.
    """

    def __init__(self, events: Iterator, validate: Callable[[str, dict], Tuple[bool, List[dict]]],
                 max_buffer_bytes: int = 256 * 1024) -> None:
        self._events = events
        self._validate = validate
        self._max = max_buffer_bytes

    def __iter__(self) -> Iterator:
        pending: Dict[str, Dict] = {}
        for ev in self._events:
            if isinstance(ev, ToolCallStarted):
                pending[ev.call_id] = {"start": ev, "deltas": [], "bytes": 0}
                continue
            if isinstance(ev, ToolArgumentDelta):
                slot = pending.get(ev.call_id)
                if slot is None:
                    continue
                slot["bytes"] += len(ev.partial_json.encode())
                if slot["bytes"] > self._max:
                    yield ResponseFailed(code="tool_arguments_too_large",
                                         message="tool_arguments_too_large: buffered tool arguments exceeded the configured limit; "
                                         "the tool call was withheld and never became actionable",
                                         retryable=False)
                    return
                slot["deltas"].append(ev)
                continue
            if isinstance(ev, ToolCallCompleted):
                slot = pending.pop(ev.call_id, None)
                if slot is None:
                    continue
                ok, failures = self._validate(ev.name, ev.arguments)
                if not ok:
                    yield ResponseFailed(
                        code="invalid_tool_arguments",
                        message=(f"invalid_tool_arguments: upstream produced schema-invalid arguments for {ev.name}: "
                             f"{failures}; the tool call was withheld and never became actionable"),
                        retryable=False)
                    return
                yield slot["start"]
                for d in slot["deltas"]:
                    yield d
                yield ev
                continue
            yield ev
