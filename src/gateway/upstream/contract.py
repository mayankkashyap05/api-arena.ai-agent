"""Owned typed-event contract checks; no network or account transport.

Useful to qualify future adapters before wiring them into the gateway. This
validator does not execute tools, retry operations, or persist conversations.
"""
from __future__ import annotations

import time
from typing import Iterator

from ..errors import GatewayError
from ..events import Event
from .base import Upstream, UpstreamRequest


class ContractViolation(GatewayError):
    def __init__(self, message: str):
        super().__init__("upstream_contract_violation", message, 502)


def checked_events(adapter: Upstream, request: UpstreamRequest, *, timeout: float = 30) -> Iterator[Event]:
    """Validate a cooperative synchronous provider's event lifecycle.

    Deadline checks happen between yields, not inside blocked provider code.
    A future out-of-process transport MUST supply its own interruptible reads.
    IDs are local to this turn; session correlation remains the Store's job.
    """
    started = terminal = False
    pending = {}
    completed = set()
    deadline = time.monotonic() + timeout
    stream = iter(adapter.produce(request))
    try:
        for event in stream:
            if time.monotonic() > deadline:
                raise ContractViolation("cooperative event deadline exceeded")
            kind = getattr(event, "type", None)
            if terminal:
                raise ContractViolation("event after terminal completion")
            if kind == "mock_marker":
                if started:
                    raise ContractViolation("late fixture marker")
            elif kind == "response_started":
                if started:
                    raise ContractViolation("duplicate response start")
                started = True
            elif kind in {"response_cancelled", "response_failed"}:
                terminal = True
            elif not started:
                raise ContractViolation("event before response start")
            elif kind == "tool_call_started":
                if not event.call_id or event.call_id in pending or event.call_id in completed:
                    raise ContractViolation("duplicate or empty tool call identifier")
                if event.name not in {t["name"] for t in request.tools}:
                    raise ContractViolation("tool not declared by client")
                pending[event.call_id] = event.name
            elif kind == "tool_argument_delta":
                if event.call_id not in pending:
                    raise ContractViolation("argument delta without pending call")
            elif kind == "tool_call_completed":
                if pending.pop(event.call_id, None) != event.name:
                    raise ContractViolation("completion without matching tool start")
                if not isinstance(event.arguments, dict):
                    raise ContractViolation("tool arguments must be an object")
                completed.add(event.call_id)
            elif kind == "response_completed":
                if pending:
                    raise ContractViolation("incomplete tool arguments at completion")
                terminal = True
            elif kind not in {"text_delta", "usage_update"}:
                raise ContractViolation("unknown event type")
            yield event
        if not terminal:
            raise ContractViolation("provider terminated without terminal event")
    finally:
        close = getattr(stream, "close", None)
        if close:
            close()
