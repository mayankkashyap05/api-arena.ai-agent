"""Provider-independent upstream interface.

A future authorized Arena adapter must implement exactly this interface and
be selected ONLY by explicit configuration. There is no provider fallback:
if no adapter is configured the gateway returns an explicit error.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from threading import Event as CancellationEvent
from typing import Iterator, List, Optional

from ..events import Event


@dataclass
class ToolResultEnvelope:
    call_id: str
    name: str
    result: dict
    is_error: bool = False


@dataclass
class UpstreamRequest:
    model: str
    system: str
    messages: list                      # protocol-neutral: [{role, content:[blocks]}]
    tools: list                         # normalized [{name, description, input_schema}]
    tool_choice: Optional[dict] = None
    tool_results: List[ToolResultEnvelope] = field(default_factory=list)
    scenario: str = "text"              # mock routing only; not an Arena concept
    history_tool_results: List[ToolResultEnvelope] = field(default_factory=list)
    session_id: str = ""
    turn_id: str = ""
    nonce: str = ""
    cancel_event: CancellationEvent = field(default_factory=CancellationEvent)


class Upstream:
    """Abstract upstream. Implementations must be cancellable: the consumer
    stops iterating, and the implementation must notice and stop producing."""

    name = "abstract"

    def describe(self) -> dict:  # surface for /health and docs
        raise NotImplementedError

    def produce(self, req: UpstreamRequest) -> Iterator[Event]:
        raise NotImplementedError

    def check_cancelled(self) -> None:
        """Called by adapters between events; raises StopIteration to end."""
        raise NotImplementedError
