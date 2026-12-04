"""Session/request state, correlation, idempotency, replay and cancellation.

Phase 4A changes (see docs/phase4a-changes.md):

* **Replay-aware idempotency (Issue C).** A tool result is identified by
  (call_id, payload_hash). Submitting the same pair again is a *replay*: it is
  acknowledged without re-applying the transition. Submitting a *different*
  payload for an already-accepted call is a *conflict* and is rejected.
* **Correlation.** Explicit sessions never fall back to another session.
  HTTP calls are scoped to a credential and protocol, and headerless
  Anthropic continuations also prove the originating transcript prefix.
* **Bounded memory.** Sessions are capped (LRU), calls are capped per session,
  and finished turns are pruned after a TTL.
* **Single cancellation primitive** used by every path (admin, disconnect,
  timeout, writer failure, shutdown, expiry).
"""
from __future__ import annotations

import hashlib
import json
import secrets
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

from .errors import GatewayError


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(12)}"


def payload_hash(payload) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


class CallState:
    STARTED = "started"
    AWAITING_CLIENT = "awaiting_client"
    RESULT_ACCEPTED = "result_accepted"
    RESULT_ERROR_ACCEPTED = "result_error_accepted"
    DENIED = "denied"
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    INVALID = "invalid"          # validation failed; never actionable

    TERMINAL = {RESULT_ACCEPTED, RESULT_ERROR_ACCEPTED, DENIED, CANCELLED, EXPIRED, INVALID}


@dataclass
class ToolCall:
    call_id: str
    name: str
    arguments: dict
    state: str = CallState.STARTED
    result: Optional[dict] = None
    result_hash: Optional[str] = None
    accepted_at: Optional[float] = None
    owner_session: str = ""      # "" for stateless/global calls

    @property
    def terminal(self) -> bool:
        return self.state in CallState.TERMINAL


@dataclass
class Turn:
    turn_id: str
    session_id: str
    model: str
    client_scope: Optional[Tuple[str, str, str]] = None
    transcript: Optional[str] = None
    calls: Dict[str, ToolCall] = field(default_factory=dict)
    cancelled: bool = False
    created: float = field(default_factory=time.monotonic)
    finished: Optional[float] = None
    cancel_reason: Optional[str] = None

    def pending_calls(self) -> Dict[str, ToolCall]:
        return {cid: c for cid, c in self.calls.items() if c.state == CallState.AWAITING_CLIENT}

    def terminal(self) -> bool:
        return self.cancelled or (bool(self.calls) and all(c.terminal for c in self.calls.values()))


@dataclass
class Session:
    session_id: str
    stateless: bool = False
    created: float = field(default_factory=time.monotonic)
    last_seen: float = field(default_factory=time.monotonic)
    turns: "OrderedDict[str, Turn]" = field(default_factory=OrderedDict)

    def touch(self) -> None:
        self.last_seen = time.monotonic()


class Store:
    def __init__(self, ttl_seconds: float = 3600.0, max_sessions: int = 512,
                 max_calls_per_session: int = 2048, turn_retention_seconds: float = 900.0) -> None:
        self._lock = threading.RLock()
        self._sessions: "OrderedDict[str, Session]" = OrderedDict()
        self._ttl = ttl_seconds
        self._max_sessions = max_sessions
        self._max_calls = max_calls_per_session
        self._turn_retention = turn_retention_seconds

    # ---------------- sessions -------------------------------------------------
    def create_session(self, session_id: Optional[str] = None, stateless: bool = False) -> Session:
        with self._lock:
            sid = session_id or new_id("sess")
            s = Session(session_id=sid, stateless=stateless)
            self._sessions[sid] = s
            self._sessions.move_to_end(sid)
            while len(self._sessions) > self._max_sessions:
                old_sid, _ = self._sessions.popitem(last=False)
                if old_sid == sid:
                    self._sessions[sid] = s
                    break
            return s

    def get_session(self, session_id: Optional[str], create: bool = False) -> Session:
        with self._lock:
            if not session_id:
                # Stateless correlation bucket (Issue B): a single shared registry
                # for clients that supply full history and no session id.
                key = "__stateless__"
                s = self._sessions.get(key)
                if s is None:
                    s = self.create_session(key, stateless=True)
                s.touch()
                self._sessions.move_to_end(key)
                return s
            s = self._sessions.get(session_id)
            if s is None:
                if not create:
                    raise GatewayError("unknown_session",
                                       f"session {session_id!r} does not exist or expired",
                                       404, error_class="not_found_error")
                s = self.create_session(session_id)
            s.touch()
            self._sessions.move_to_end(session_id)
            return s

    def sessions(self) -> Dict[str, Session]:
        with self._lock:
            return dict(self._sessions)

    def purge_expired(self, now: Optional[float] = None) -> int:
        now = time.monotonic() if now is None else now
        removed = 0
        with self._lock:
            for sid in [sid for sid, s in self._sessions.items() if now - s.last_seen > self._ttl]:
                del self._sessions[sid]
                removed += 1
            for s in self._sessions.values():
                for tid in [t for t, turn in s.turns.items()
                            if turn.finished is not None and now - turn.finished > self._turn_retention]:
                    del s.turns[tid]
        return removed

    # ---------------- turns / calls -------------------------------------------
    def start_turn(self, session: Session, model: str, *, client_scope=None, transcript=None) -> Turn:
        with self._lock:
            if len(session.turns) >= self._max_calls:
                while session.turns:
                    session.turns.popitem(last=False)
            t = Turn(turn_id=new_id("turn"), session_id=session.session_id, model=model,
                     client_scope=client_scope, transcript=transcript)
            session.turns[t.turn_id] = t
            return t

    def finish_turn(self, turn: Turn) -> None:
        with self._lock:
            turn.finished = time.monotonic()

    def register_call(self, turn: Turn, call_id: str, name: str, arguments: dict,
                      awaiting: bool = True) -> ToolCall:
        with self._lock:
            if call_id in turn.calls:
                raise GatewayError("duplicate_call_id", f"call id {call_id!r} already used in this turn", 409)
            c = ToolCall(call_id=call_id, name=name, arguments=arguments,
                         owner_session=turn.session_id)
            if awaiting:
                c.state = CallState.AWAITING_CLIENT
            turn.calls[call_id] = c
            return c

    def find_call(self, session: Session, call_id: str, *,
                  client_scope=None, evidence=None) -> Tuple[Optional[Turn], Optional[ToolCall]]:
        with self._lock:
            for turn in reversed(session.turns.values()):
                call = turn.calls.get(call_id)
                if call is None or (client_scope is not None and client_scope != turn.client_scope):
                    continue
                if turn.transcript is not None and client_scope is not None:
                    if evidence != (turn.transcript, call.name, call.arguments):
                        continue
                return turn, call
            return None, None

    # ---------------- result submission ---------------------------------------
    def submit_result(self, session: Session, call_id: str, payload: dict,
                      is_error: bool, *, client_scope=None, evidence=None) -> Tuple[ToolCall, bool]:
        """Accept a tool result. Returns (call, replayed).

        Raises for: unknown id, late-after-cancel, conflict (different payload
        for an accepted call), result after denial/expiry/invalid state.

        Cross-session submissions are reported as `unknown_call_id` (404) rather
        than as a conflict, so a client cannot probe for calls owned by another
        session. The owning session's accepted result is never modified.
        """
        with self._lock:
            turn, call = self.find_call(session, call_id, client_scope=client_scope, evidence=evidence)
            if call is None:
                raise GatewayError(
                    "unknown_call_id",
                    f"call id {call_id!r} was never issued in this session; "
                    "results are correlated by id, not by payload",
                    404, error_class="not_found_error")
            if call.owner_session and call.owner_session != session.session_id and not session.stateless:
                raise GatewayError("cross_session_result",
                                   f"call {call_id!r} belongs to another session", 409)
            if turn is not None and turn.cancelled:
                raise GatewayError("late_result_after_cancel",
                                   f"call {call_id!r} was cancelled; a late result must not be applied",
                                   409)
            h = payload_hash([payload, is_error])
            if call.state in (CallState.RESULT_ACCEPTED, CallState.RESULT_ERROR_ACCEPTED):
                if call.result_hash == h:
                    return call, True            # legitimate history replay
                raise GatewayError("conflicting_result",
                                   f"call {call_id!r} already has a different accepted result", 409)
            if call.state == CallState.DENIED:
                raise GatewayError("result_after_denial", f"call {call_id!r} was denied and is terminal", 409)
            if call.state == CallState.CANCELLED:
                raise GatewayError("late_result_after_cancel", f"call {call_id!r} was cancelled", 409)
            if call.state == CallState.EXPIRED:
                raise GatewayError("result_after_expiry", f"call {call_id!r} expired", 409)
            if call.state == CallState.INVALID:
                raise GatewayError("result_for_invalid_call",
                                   f"call {call_id!r} never became actionable", 409)
            if call.state != CallState.AWAITING_CLIENT:
                raise GatewayError("result_before_request",
                                   f"call {call_id!r} is not awaiting a client result", 409)
            call.result = payload
            call.result_hash = h
            call.state = CallState.RESULT_ERROR_ACCEPTED if is_error else CallState.RESULT_ACCEPTED
            call.accepted_at = time.monotonic()
            return call, False

    def deny_call(self, session: Session, call_id: str, reason: str = "client denied") -> ToolCall:
        with self._lock:
            turn, call = self.find_call(session, call_id)
            if call is None:
                raise GatewayError("unknown_call_id", f"call id {call_id!r} was never issued", 404)
            if call.state != CallState.AWAITING_CLIENT:
                raise GatewayError("deny_invalid_state", f"call {call_id!r} is {call.state}, cannot deny", 409)
            call.state = CallState.DENIED
            call.result = {"denied": True, "reason": reason}
            call.result_hash = payload_hash(call.result)
            return call

    def mark_invalid(self, turn: Turn, call_id: str) -> None:
        with self._lock:
            call = turn.calls.get(call_id)
            if call is not None and call.state == CallState.STARTED:
                call.state = CallState.INVALID

    # ---------------- the single cancellation primitive -----------------------
    def cancel_turn(self, session: Session, turn_id: str, reason: str,
                    idempotent: bool = False) -> "Optional[Turn]":
        with self._lock:
            turn = session.turns.get(turn_id)
            if turn is None:
                if idempotent:
                    return None
                raise GatewayError("unknown_turn", f"turn {turn_id!r} not found", 404)
            if turn.cancelled:
                if idempotent:
                    return turn
                raise GatewayError("already_cancelled", f"turn {turn_id!r} already cancelled", 409)
            turn.cancelled = True
            turn.cancel_reason = reason
            for call in turn.calls.values():
                if call.state in (CallState.STARTED, CallState.AWAITING_CLIENT):
                    call.state = CallState.CANCELLED
            self.finish_turn(turn)
            return turn

    def stats(self) -> dict:
        with self._lock:
            n_sessions = len(self._sessions)
            n_turns = sum(len(s.turns) for s in self._sessions.values())
            n_calls = sum(len(t.calls) for s in self._sessions.values() for t in s.turns.values())
        return {"sessions": n_sessions, "turns": n_turns, "calls": n_calls, "max_sessions": self._max_sessions}
