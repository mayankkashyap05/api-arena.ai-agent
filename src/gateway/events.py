"""Typed internal event model shared by all protocol encoders.

These are internal design concepts. They are NOT Arena wire events and are
not claimed to correspond to any provider's format.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Event:
    type: str


@dataclass
class ResponseStarted(Event):
    model: str
    message_id: str
    turn_id: str

    def __init__(self, model: str, message_id: str, turn_id: str) -> None:
        super().__init__("response_started")
        self.model = model
        self.message_id = message_id
        self.turn_id = turn_id


@dataclass
class TextDelta(Event):
    text: str

    def __init__(self, text: str) -> None:
        super().__init__("text_delta")
        self.text = text


@dataclass
class ToolCallStarted(Event):
    index: int
    call_id: str
    name: str

    def __init__(self, index: int, call_id: str, name: str) -> None:
        super().__init__("tool_call_started")
        self.index = index
        self.call_id = call_id
        self.name = name


@dataclass
class ToolArgumentDelta(Event):
    call_id: str
    partial_json: str

    def __init__(self, call_id: str, partial_json: str) -> None:
        super().__init__("tool_argument_delta")
        self.call_id = call_id
        self.partial_json = partial_json


@dataclass
class ToolCallCompleted(Event):
    call_id: str
    name: str
    arguments: dict
    invalid: bool = False

    def __init__(self, call_id: str, name: str, arguments: dict, invalid: bool = False) -> None:
        super().__init__("tool_call_completed")
        self.call_id = call_id
        self.name = name
        self.arguments = arguments
        self.invalid = invalid


@dataclass
class UsageUpdate(Event):
    input_tokens: int
    output_tokens: int

    def __init__(self, input_tokens: int, output_tokens: int) -> None:
        super().__init__("usage_update")
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens


@dataclass
class ResponseCompleted(Event):
    stop_reason: str  # "end_turn" | "tool_use" | "stop" | "tool_calls"

    def __init__(self, stop_reason: str) -> None:
        super().__init__("response_completed")
        self.stop_reason = stop_reason


@dataclass
class ResponseFailed(Event):
    code: str
    message: str
    retryable: bool = False

    def __init__(self, code: str, message: str, retryable: bool = False) -> None:
        super().__init__("response_failed")
        self.code = code
        self.message = message
        self.retryable = retryable


@dataclass
class ResponseCancelled(Event):
    def __init__(self) -> None:
        super().__init__("response_cancelled")


@dataclass
class MockMarker(Event):
    """Identifies content as mock-generated (never presented as a real model)."""

    def __init__(self) -> None:
        super().__init__("mock_marker")
