"""Version 1 owned stdio wire codec. No provider-specific transport fields."""
from dataclasses import asdict
from .. import events

VERSION = 1
MAX_LINE = 2 * 1024 * 1024
CAPABILITIES = ['text', 'streaming', 'external_tools', 'tool_results', 'sessions', 'cancellation']
EVENTS = {c.__name__: c for c in (
    events.MockMarker, events.ResponseStarted, events.TextDelta,
    events.ToolCallStarted, events.ToolArgumentDelta, events.ToolCallCompleted,
    events.ResponseCompleted, events.ResponseCancelled, events.ResponseFailed,
    events.UsageUpdate)}
BY_TYPE = {c.__name__: name for name, c in EVENTS.items()}


def encode_event(event):
    return {'class': type(event).__name__, 'data': asdict(event)}


def decode_event(value):
    if not isinstance(value, dict) or set(value) != {'class', 'data'}:
        raise ValueError('invalid event envelope')
    cls = EVENTS.get(value['class'])
    if cls is None or not isinstance(value['data'], dict):
        raise ValueError('unknown event')
    data = dict(value['data'])
    kind = data.pop('type', None)
    # Exact constructor keys and types, including rejecting bool-as-int.
    import inspect
    signature = inspect.signature(cls)
    if set(data) != set(signature.parameters):
        raise ValueError('invalid event fields')
    for name, parameter in signature.parameters.items():
        expected = parameter.annotation
        types = {'str': str, 'int': int, 'bool': bool, 'dict': dict}
        typ = types.get(expected, expected)
        if typ in (str, int, bool, dict) and type(data[name]) is not typ:
            raise ValueError('invalid event field type')
    result = cls(**data)
    if kind != result.type:
        raise ValueError('inconsistent event type')
    return result
