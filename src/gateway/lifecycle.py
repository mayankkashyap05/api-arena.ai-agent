"""Unified cancellation and turn lifecycle (Phase 4A).

Every cancel path — admin cancel, client disconnect, heartbeat/write failure,
stream timeout, producer exception, queue cancellation, pending-result cancel,
shutdown, session expiry — goes through `Gateway.cancel_turn()` which:

  1. sets the turn's cancel event (observed by producer AND writer),
  2. cancels the turn's queue,
  3. notifies the upstream adapter (mock/lab) to stop producing,
  4. transitions the store: turn.cancelled=True, pending calls -> CANCELLED,
  5. unregisters the active turn exactly once (idempotent).

Cancellation never claims to undo a completed side effect; docs/limitations.md
records this. A cancelled turn's calls are terminal and late results are rejected.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Dict, Optional

from .errors import GatewayError
from .streaming import BoundedQueue


@dataclass
class ActiveTurn:
    turn_id: str
    session_id: str
    event: threading.Event
    queue: BoundedQueue
    request_id: str = ""
    started: float = field(default_factory=time.monotonic)
    cancelled: bool = False
    cancel_reason: str = ""
    completed: bool = False      # normal end-of-stream reached; EOF is not a disconnect


class TurnRegistry:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._active: Dict[str, ActiveTurn] = {}

    def add(self, turn_id: str, session_id: str, ev: threading.Event, q: BoundedQueue,
            request_id: str = "") -> ActiveTurn:
        with self._lock:
            at = ActiveTurn(turn_id=turn_id, session_id=session_id, event=ev, queue=q,
                            request_id=request_id)
            self._active[turn_id] = at
            return at

    def drop(self, turn_id: str) -> None:
        with self._lock:
            self._active.pop(turn_id, None)

    def get(self, turn_id: str) -> Optional[ActiveTurn]:
        with self._lock:
            return self._active.get(turn_id)

    def mark_completed(self, turn_id: str) -> None:
        with self._lock:
            at = self._active.get(turn_id)
            if at is not None:
                at.completed = True

    def for_session(self, session_id: str) -> list:
        with self._lock:
            return [a for a in self._active.values() if a.session_id == session_id]

    def count(self) -> int:
        with self._lock:
            return len(self._active)

    def all(self) -> list:
        with self._lock:
            return list(self._active.values())
