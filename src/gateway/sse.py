"""Server-sent event encoding and a bounded, cancellable event queue.

Backpressure: each stream owns a bounded queue. A producer trying to push
into a full queue blocks (up to a timeout) instead of buffering without
limit. If the consumer disconnects, the writer closes the stream and sets
the cancellation event, which the upstream producer observes.
"""
from __future__ import annotations

import json
import threading
from collections import deque
from typing import Any, Dict, Optional


class BoundedQueue:
    def __init__(self, maxsize: int = 64) -> None:
        self.maxsize = maxsize
        self._q: deque = deque()
        self._cv = threading.Condition()
        self._closed = False
        self._cancelled = threading.Event()

    def put(self, item: Any, timeout: float = 30.0) -> bool:
        """Block while full. Returns False if closed/cancelled first."""
        end = None
        import time
        end = time.monotonic() + timeout
        with self._cv:
            while len(self._q) >= self.maxsize and not self._closed and not self._cancelled.is_set():
                remaining = end - time.monotonic()
                if remaining <= 0:
                    return False
                self._cv.wait(min(remaining, 0.2))
            if self._closed or self._cancelled.is_set():
                return False
            self._q.append(item)
            self._cv.notify_all()
            return True

    def get(self, timeout: float = 0.25) -> Optional[Any]:
        import time
        end = time.monotonic() + timeout
        with self._cv:
            while not self._q:
                remaining = end - time.monotonic()
                if remaining <= 0 or self._closed or self._cancelled.is_set():
                    return None
                self._cv.wait(min(remaining, 0.1))
            item = self._q.popleft()
            self._cv.notify_all()
            return item

    def qsize(self) -> int:
        with self._cv:
            return len(self._q)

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

    @property
    def cancelled(self) -> bool:
        return self._cancelled.is_set()


def encode(event: str, data: Dict[str, Any], event_id: Optional[str] = None) -> bytes:
    lines = []
    if event_id:
        lines.append(f"id: {event_id}")
    if event:
        lines.append(f"event: {event}")
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    lines.append(f"data: {body}")
    return ("\n".join(lines) + "\n\n").encode("utf-8")


def data_only(data: Dict[str, Any], event_id: Optional[str] = None) -> bytes:
    """SSE frame with only a data line (OpenAI style)."""
    return encode("", data, event_id)


def comment(text: str = "ping") -> bytes:
    return f": {text}\n\n".encode("utf-8")


def split_multibyte(text: str) -> tuple:
    """(head, tail) split for a string; used to prove UTF-8 correctness at
    delta boundaries (the first delta may end mid-character when encoded
    per-grapheme)."""
    if len(text) <= 1:
        return text, ""
    return text[: len(text) // 2], text[len(text) // 2 :]
