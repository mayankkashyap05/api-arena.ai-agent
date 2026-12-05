"""Project-owned stateful contract fixture. NOT an AI model or Arena adapter.

Private inherited pipes only. Does not read client files or execute tools.
"""
import json
import hashlib
import sys
from dataclasses import fields

from .base import UpstreamRequest, ToolResultEnvelope
from .lab import LabUpstream
from ..events import ResponseStarted, TextDelta, ResponseCompleted, ToolCallStarted, ToolCallCompleted, ToolArgumentDelta
from ..registry import Registry
from .worker_wire import VERSION, MAX_LINE, CAPABILITIES, encode_event


def main():
    sessions = {}
    sequence = 0
    command_number = 0
    negotiated = False
    def reply(command, kind, **payload):
        nonlocal sequence
        sequence += 1
        print(json.dumps(dict(id=command['id'], seq=sequence, kind=kind, **payload)), flush=True)

    while True:
        line = sys.stdin.buffer.readline(MAX_LINE + 1)
        if not line:
            return 0
        if len(line) > MAX_LINE or not line.endswith(b'\n'):
            return 2
        command = json.loads(line)
        if not isinstance(command, dict) or set(command) != {'id', 'op', 'payload'}:
            return 2
        if type(command['id']) is not int or command['id'] != command_number + 1:
            return 2
        command_number = command['id']
        op, payload = command['op'], command['payload']
        if not isinstance(op, str) or not isinstance(payload, dict):
            return 2
        if not negotiated and op != 'hello':
            return 2
        if op == 'hello':
            if negotiated or payload != {'version': VERSION} or type(payload.get('version')) is not int:
                return 2
            negotiated = True
            reply(command, 'hello', version=VERSION, capabilities=CAPABILITIES,
                  identity='owned-contract-worker-not-a-model')
        elif op == 'open':
            if set(payload) != {'session_id'} or not isinstance(payload['session_id'], str) or not 1 <= len(payload['session_id']) <= 128:
                return 2
            sid = payload['session_id']
            if sid in sessions or len(sessions) >= 512:
                reply(command, 'error', code='session_conflict')
            else:
                sessions[sid] = {'calls': {}, 'results': {}, 'turns': set(), 'issued_requests': set()}
                reply(command, 'opened', session_id=sid)
        elif op == 'close':
            if set(payload) != {'session_id'} or not isinstance(payload['session_id'], str):
                return 2
            sessions.pop(payload['session_id'], None)
            reply(command, 'closed')
        elif op == 'shutdown':
            if payload:
                return 2
            sessions.clear()
            reply(command, 'shutdown')
            return 0
        elif op == 'turn':
            allowed = {f.name for f in fields(UpstreamRequest)} - {'cancel_event'}
            if set(payload) != allowed:
                return 2
            if any(not isinstance(payload[key], str) for key in (
                    'model', 'system', 'session_id', 'turn_id', 'nonce', 'scenario')):
                return 2
            if any(not isinstance(payload[key], list) for key in (
                    'messages', 'tools', 'tool_results', 'history_tool_results')):
                return 2
            for result in payload['tool_results'] + payload['history_tool_results']:
                if (not isinstance(result, dict) or set(result) != {'call_id','name','result','is_error'}
                        or not isinstance(result['call_id'], str) or not isinstance(result['name'], str)
                        or not isinstance(result['result'], dict) or type(result['is_error']) is not bool):
                    return 2
            state = sessions.get(payload['session_id'])
            if state is None or payload['turn_id'] in state['turns']:
                reply(command, 'error', code='unknown_session_or_duplicate_turn')
                continue
            state['turns'].add(payload['turn_id'])
            if len(state['turns']) > 2048:
                reply(command, 'error', code='session_limit')
                continue
            results = [ToolResultEnvelope(**r) for r in payload['tool_results']]
            history = [ToolResultEnvelope(**r) for r in payload['history_tool_results']]
            replay_only = bool(results) and all(r.call_id in state['results'] for r in results)
            invalid = False
            for result in results + history:
                signature = hashlib.sha256(json.dumps([result.result, result.is_error], sort_keys=True).encode()).hexdigest()
                if state['calls'].get(result.call_id) != result.name:
                    invalid = True
                if result.call_id in state['results'] and state['results'][result.call_id] != signature:
                    invalid = True
            if invalid:
                reply(command, 'error', code='unknown_or_conflicting_result')
                continue
            for result in results + history:
                state['results'][result.call_id] = hashlib.sha256(json.dumps([result.result, result.is_error], sort_keys=True).encode()).hexdigest()
            payload['tool_results'], payload['history_tool_results'] = results, history
            request = UpstreamRequest(**payload)
            if request.tool_choice not in (None, 'auto', {'type': 'auto'}):
                reply(command, 'error', code='unsupported_tool_choice')
                continue
            registry = Registry()
            registry.load(request.tools, 'anthropic')
            request_key = hashlib.sha256(json.dumps([request.messages, request.system, request.tools],
                                                    sort_keys=True).encode()).hexdigest()
            ambiguous_retry = not results and request_key in state['issued_requests']
            if replay_only or ambiguous_retry:
                # Do not reissue a dependent hop when its first result is
                # replayed after a lost HTTP response.
                produced = [ResponseStarted(request.model, 'msg_replay_' + request.turn_id, request.turn_id),
                            TextDelta('Owned worker fixture: replay accepted; no operation reissued. '
                                      'Delivery may be uncertain; client must resolve outstanding calls.'),
                            ResponseCompleted('end_turn')]
            elif (request.messages and request.messages[-1].get('content') == 'owned-api-anything-health'
                  and not results):
                # One narrowly scoped acceptance operation, never a general
                # API catalog selector or a gateway-side executor.
                name = 'call_operation'
                call_id = 'call_owned_' + request.nonce
                args = {'site': 'local-fixture', 'op': 'health', 'args': {}}
                produced = [ResponseStarted(request.model, 'msg_' + request.turn_id, request.turn_id),
                            ToolCallStarted(0, call_id, name), ToolArgumentDelta(call_id, json.dumps(args)),
                            ToolCallCompleted(call_id, name, args), ResponseCompleted('tool_use')]
            else:
                produced = LabUpstream().produce(request)
            for event in produced:
                if event.type == 'tool_call_completed':
                    valid, _ = registry.validate_arguments(event.name, event.arguments, 65536)
                    if not valid:
                        reply(command, 'error', code='invalid_tool_arguments')
                        return 2
                    if event.call_id in state['calls']:
                        return 2
                    state['calls'][event.call_id] = event.name
                    state['issued_requests'].add(request_key)
                reply(command, 'event', event=encode_event(event))
            reply(command, 'end')
        else:
            return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
