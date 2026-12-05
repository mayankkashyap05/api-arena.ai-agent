"""Bounded private-pipe subprocess mediator for the owned contract fixture.

One worker per gateway; turns serialized. A failed/cancelled generation is
never restarted automatically: uncertain tool delivery must not be retried.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
from dataclasses import asdict

from ..errors import GatewayError
from ..events import ResponseCancelled
from .base import Upstream
from .contract import checked_events
from .worker_wire import VERSION, MAX_LINE, CAPABILITIES, decode_event


class WorkerUnavailable(GatewayError):
    def __init__(self, message='owned worker unavailable; delivery may be uncertain; no retry performed'):
        super().__init__('worker_unavailable', message, 503)


class WorkerUpstream(Upstream):
    name = 'owned-contract-worker'

    def __init__(self, *, command=None, timeout=10.0, session_ttl=3600, max_sessions=512, tracer=None):
        self.command = command or [sys.executable, '-P', '-u', '-m', 'gateway.upstream.owned_worker']
        self.timeout = timeout
        self.session_ttl = session_ttl
        self.max_sessions = max_sessions
        self.tracer = tracer
        self.process = None
        self.reader = None
        self.writer = None
        self.inbox = queue.Queue(maxsize=64)
        self.lock = threading.Lock()
        self.cleanup_lock = threading.Lock()
        self.failed = False
        self.sessions = {}
        self.expired = set()
        self.sequence = 0
        self.request_number = 0

    def describe(self):
        return dict(adapter=self.name, is_mock=True, is_real_model=False, is_arena=False,
                    transport='private-stdio-v1', state=('unavailable' if self.failed or (self.process and self.process.poll() is not None)
                        else 'running' if self.process else 'not_started'), available=not self.failed and (self.process is None or self.process.poll() is None),
                    worker_pid=self.process.pid if self.process and self.process.poll() is None else None,
                    capabilities=CAPABILITIES, actual_reasoning=False)

    def _read_loop(self):
        try:
            while True:
                line = self.process.stdout.readline(MAX_LINE + 1)
                if not line or len(line) > MAX_LINE or not line.endswith(b'\n'):
                    if not line:
                        raise EOFError('worker closed stdout')
                    raise ValueError('partial or oversized event')
                value = json.loads(line, parse_constant=lambda value: (_ for _ in ()).throw(ValueError("non-finite JSON")))
                self.inbox.put(value, timeout=0.5)
        except (ValueError, OSError, queue.Full, EOFError) as error:
            try:
                self.inbox.put_nowait(None)
            except queue.Full:
                pass
            if not isinstance(error, EOFError) and self.process and self.process.poll() is None:
                self.process.kill()

    def _start(self):
        if self.failed:
            raise WorkerUnavailable()
        if self.process is not None:
            return
        # Do not hand gateway credentials, proxy/account environment, or user
        # Python startup hooks to the owned subprocess.
        env = {k: v for k, v in os.environ.items() if k.upper() in {
            'PATH', 'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP', 'LANG'}}
        env['PYTHONNOUSERSITE'] = '1'
        env['PYTHONPATH'] = str(Path(__file__).resolve().parents[2])
        self.process = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, env=env, bufsize=0)
        self.reader = threading.Thread(target=self._read_loop, name='gateway-worker-reader', daemon=True)
        self.reader.start()
        hello = self._rpc('hello', {'version': VERSION})
        if (set(hello) != {'id', 'seq', 'kind', 'version', 'capabilities', 'identity'}
                or hello['kind'] != 'hello' or type(hello['version']) is not int or hello['version'] != VERSION
                or hello['capabilities'] != CAPABILITIES
                or hello['identity'] != 'owned-contract-worker-not-a-model'):
            raise WorkerUnavailable('invalid worker handshake or capabilities')

    def _send(self, op, payload):
        self.request_number += 1
        rid = self.request_number
        raw = (json.dumps(dict(id=rid, op=op, payload=payload)) + '\n').encode()
        if len(raw) > MAX_LINE:
            raise WorkerUnavailable('worker request exceeds contract limit')
        failure = []
        def write():
            try:
                view = memoryview(raw)
                while view:
                    n = self.process.stdin.write(view)
                    if not n:
                        raise OSError('closed pipe')
                    view = view[n:]
            except (OSError, ValueError) as error:
                failure.append(error)
        self.writer = threading.Thread(target=write, name='gateway-worker-writer', daemon=True)
        self.writer.start()
        self.writer.join(self.timeout)
        if self.writer.is_alive() or failure:
            raise WorkerUnavailable('worker write timed out or failed')
        return rid

    def _receive(self, rid, deadline, cancel=None):
        while True:
            if cancel is not None and cancel.is_set():
                raise InterruptedError('client cancelled worker generation')
            if time.monotonic() >= deadline:
                raise WorkerUnavailable('worker deadline exceeded; no automatic retry')
            try:
                value = self.inbox.get(timeout=min(0.05, max(0.001, deadline-time.monotonic())))
            except queue.Empty:
                continue
            if (not isinstance(value, dict) or type(value.get('id')) is not int or value.get('id') != rid
                    or type(value.get('seq')) is not int or value['seq'] != self.sequence + 1
                    or not isinstance(value.get('kind'), str)):
                raise WorkerUnavailable('invalid, duplicate or out-of-order worker event')
            self.sequence = value['seq']
            return value

    def _rpc(self, op, payload):
        rid = self._send(op, payload)
        value = self._receive(rid, time.monotonic() + self.timeout)
        expected = {'open': 'opened', 'close': 'closed', 'shutdown': 'shutdown'}.get(op)
        if expected and value['kind'] != expected:
            raise WorkerUnavailable('worker rejected lifecycle command')
        expected_keys = {'open': {'session_id'}, 'close': set(), 'shutdown': set()}.get(op)
        if expected_keys is not None and set(value) != {'id', 'seq', 'kind'} | expected_keys:
            raise WorkerUnavailable('malformed lifecycle acknowledgement')
        return value

    def _events(self, request):
        payload = {k: v for k, v in request.__dict__.items() if k != 'cancel_event'}
        payload['tool_results'] = [asdict(r) for r in request.tool_results]
        payload['history_tool_results'] = [asdict(r) for r in request.history_tool_results]
        normalized = []
        for message in request.messages:
            if message.get('role') == 'tool':
                normalized.append({'role': 'user', 'content': [{'type': 'tool_result',
                    'tool_use_id': message.get('tool_call_id'), 'content': message.get('content', ''),
                    'is_error': bool(message.get('is_error', False))}]})
            elif message.get('tool_calls'):
                blocks = []
                for call in message['tool_calls']:
                    function = call['function']
                    blocks.append({'type': 'tool_use', 'id': call['id'], 'name': function['name'],
                                   'input': json.loads(function.get('arguments', '{}'))})
                normalized.append({'role': 'assistant', 'content': blocks})
            else:
                normalized.append(message)
        payload['messages'] = normalized
        # Only trailing tool-result messages belong to the current hop. Older
        # results remain history, not fresh continuation triggers.
        current_ids = set()
        for message in reversed(normalized):
            blocks = message.get('content')
            if message.get('role') != 'user' or not isinstance(blocks, list):
                break
            results = [b for b in blocks if isinstance(b, dict) and b.get('type') == 'tool_result']
            if not results:
                break
            current_ids.update(b.get('tool_use_id') for b in results)
        payload['tool_results'] = [r for r in payload['tool_results'] if r['call_id'] in current_ids]
        rid = self._send('turn', payload)
        tracing = self.tracer is not None and self.tracer.enabled
        if tracing:
            self.tracer.record('worker_turn_sent', turn_id=request.turn_id,
                               current_result_count=len(payload['tool_results']),
                               history_result_count=len(payload['history_tool_results']))
            for result in payload['tool_results']:
                self.tracer.record('worker_current_result_sent', turn_id=request.turn_id,
                                   tool_call_id=result['call_id'])
        deadline = time.monotonic() + self.timeout
        count = size = 0
        while True:
            value = self._receive(rid, deadline, request.cancel_event)
            if value['kind'] == 'end' and set(value) == {'id', 'seq', 'kind'}:
                if tracing:
                    self.tracer.record('worker_turn_finished', turn_id=request.turn_id)
                return
            if value['kind'] != 'event' or set(value) != {'id', 'seq', 'kind', 'event'}:
                raise WorkerUnavailable('worker rejected turn or emitted malformed event')
            count += 1
            size += len(json.dumps(value).encode())
            if count > 10000 or size > 4 * 1024 * 1024:
                raise WorkerUnavailable('worker response limit exceeded')
            event = decode_event(value['event'])
            if event.type == 'response_started' and (event.turn_id != request.turn_id or event.model != request.model):
                raise WorkerUnavailable('worker response identity mismatch')
            yield event

    def produce(self, request):
        # Bounded waiting, no unbounded queue of provider operations.
        deadline = time.monotonic() + self.timeout
        while not self.lock.acquire(timeout=0.05):
            if request.cancel_event.is_set():
                yield ResponseCancelled()
                return
            if time.monotonic() >= deadline:
                raise WorkerUnavailable('worker busy; operation not dispatched')
        try:
            if request.cancel_event.is_set():
                yield ResponseCancelled()
                return
            self._start()
            now = time.monotonic()
            for sid, touched in list(self.sessions.items()):
                if now - touched >= self.session_ttl:
                    self._rpc('close', {'session_id': sid})
                    del self.sessions[sid]
                    # Do not restore expired identities or uncertain operations.
                    self.expired.add(sid)
            if request.session_id in self.expired:
                raise WorkerUnavailable('worker session expired; create a fresh client session')
            if request.session_id not in self.sessions:
                if len(self.sessions) >= self.max_sessions or len(self.expired) >= self.max_sessions:
                    raise WorkerUnavailable('worker session capacity exhausted')
                opened = self._rpc('open', {'session_id': request.session_id})
                if opened['session_id'] != request.session_id:
                    raise WorkerUnavailable('worker session identity mismatch')
            self.sessions[request.session_id] = now
            # checked_events validates ordering/tool membership at IPC boundary;
            # gateway Registry/GatedToolStream validates schemas before delivery.
            class Source(Upstream):
                def produce(inner, req):
                    return self._events(req)
            yield from checked_events(Source(), request, timeout=self.timeout)
        except GeneratorExit:
            self._abort()
            raise
        except InterruptedError:
            self._abort()
            yield ResponseCancelled()
        except Exception as error:
            self._abort()
            if isinstance(error, GatewayError):
                raise
            raise WorkerUnavailable() from error
        finally:
            self.lock.release()

    def _abort(self):
        with self.cleanup_lock:
            self._stop_process()

    def _stop_process(self):
        self.failed = True
        process = self.process
        if process is not None:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    process.kill()
            process.wait(timeout=2)
            for pipe in (process.stdin, process.stdout):
                if pipe:
                    pipe.close()
            for thread in (self.reader, self.writer):
                if thread and thread is not threading.current_thread():
                    thread.join(timeout=1)
        self.sessions.clear()

    def close(self):
        # Shutdown may interrupt a running turn; never wait indefinitely for it.
        if self.lock.acquire(timeout=0.1):
            try:
                if self.process and self.process.poll() is None and not self.failed:
                    try:
                        self._rpc('shutdown', {})
                        self.process.wait(timeout=1)
                    except Exception:
                        pass
            finally:
                self._abort()
                self.lock.release()
        else:
            self._abort()
