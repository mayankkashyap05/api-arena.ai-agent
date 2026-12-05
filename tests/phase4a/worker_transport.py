"""Real private-pipe lifecycle and HTTP mediation; owned fixtures only."""
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
import threading
import time
import unittest

from gateway.upstream.worker import WorkerUpstream, WorkerUnavailable
from gateway.upstream.base import UpstreamRequest
from gateway.tracing import SanitizedTracer
from tests.harness import http, SSEStream
from .base import run_gateway, stop_gateway, READ_TOOL, tool_uses


class WorkerLifecycle(unittest.TestCase):
    def request(self, **changes):
        values = dict(model='mock-claude-model', system='', messages=[{'role': 'user', 'content': 'hello'}],
                      tools=[], session_id='owned-session', turn_id=secrets.token_hex(8))
        values.update(changes)
        return UpstreamRequest(**values)

    def worker(self, **kwargs):
        worker = WorkerUpstream(**kwargs)
        self.addCleanup(worker.close)
        return worker

    def test_real_process_handshake_text_session_and_shutdown(self):
        worker = self.worker()
        events = list(worker.produce(self.request()))
        self.assertEqual(events[-1].type, 'response_completed')
        self.assertNotEqual(worker.process.pid, os.getpid())
        self.assertIn('owned-session', worker.sessions)
        worker.close()
        self.assertEqual(worker.process.returncode, 0)
        self.assertFalse(worker.reader.is_alive())
        self.assertFalse(worker.writer.is_alive())

    def test_missing_and_failed_startup(self):
        for command in (['missing-owned-worker-executable'], [sys.executable, '-c', 'raise SystemExit(2)']):
            worker = self.worker(command=command, timeout=0.3)
            with self.assertRaises(WorkerUnavailable):
                list(worker.produce(self.request()))
            self.assertTrue(worker.failed)
            with self.assertRaises(WorkerUnavailable):
                list(worker.produce(self.request()))

    def test_invalid_handshakes_partial_json_timeout_and_oversize(self):
        hello = dict(id=1, seq=1, kind='hello', version=99, capabilities=[], identity='bad')
        scripts = ["print('bad-json',flush=True)",
                   f"print({json.dumps(json.dumps(hello))},flush=True)",
                   "import time;time.sleep(2)",
                   "import sys;sys.stdout.write('{');sys.stdout.flush()",
                   "print('x' * (2*1024*1024+1),flush=True)"]
        for script in scripts:
            with self.subTest(script=script[:50]):
                worker = self.worker(command=[sys.executable, '-u', '-c', script], timeout=0.2)
                with self.assertRaises(WorkerUnavailable):
                    list(worker.produce(self.request()))
                if worker.process:
                    self.assertIsNotNone(worker.process.poll())
                    self.assertFalse(worker.reader.is_alive())

    def test_cancellation_terminates_worker_and_never_reconnects(self):
        worker = self.worker(timeout=5)
        request = self.request(messages=[{'role': 'user', 'content': 'CC-12 cancel'}])
        events = []
        thread = threading.Thread(target=lambda: events.extend(worker.produce(request)))
        thread.start()
        time.sleep(0.2)
        request.cancel_event.set()
        thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertEqual(events[-1].type, 'response_cancelled')
        self.assertIsNotNone(worker.process.poll())
        with self.assertRaises(WorkerUnavailable):
            list(worker.produce(self.request()))

    def test_session_expiration_fails_closed(self):
        worker = self.worker(session_ttl=0)
        list(worker.produce(self.request()))
        with self.assertRaises(WorkerUnavailable):
            list(worker.produce(self.request()))
        self.assertTrue(worker.failed)

    def test_capacity_overload_is_explicit(self):
        worker = self.worker(max_sessions=1)
        list(worker.produce(self.request()))
        with self.assertRaises(WorkerUnavailable):
            list(worker.produce(self.request(session_id='second')))

    def test_duplicate_and_unknown_event_rejected(self):
        from gateway.upstream.worker_wire import CAPABILITIES
        hello = dict(id=1, seq=1, kind='hello', version=1, capabilities=CAPABILITIES,
                     identity='owned-contract-worker-not-a-model')
        opened = dict(id=2, seq=2, kind='opened', session_id='owned-session')
        for bad in (dict(id=3, seq=2, kind='end'), dict(id=3, seq=3, kind='unknown'),
                    dict(id=3, seq=3, kind='event', event={'class': 'Unknown', 'data': {}})):
            script = ('import sys,json,time\n'
                      f'replies={repr([hello, opened, bad])}\n'
                      'for reply in replies:\n sys.stdin.buffer.readline();print(json.dumps(reply),flush=True)\n'
                      'time.sleep(2)\n')
            worker = self.worker(command=[sys.executable, '-u', '-c', script], timeout=0.3)
            with self.assertRaises(WorkerUnavailable):
                list(worker.produce(self.request()))
            self.assertIsNotNone(worker.process.poll())


    def test_reader_queue_overload_reaps_flooding_worker(self):
        from gateway.upstream.worker_wire import CAPABILITIES
        hello = dict(id=1, seq=1, kind='hello', version=1, capabilities=CAPABILITIES,
                     identity='owned-contract-worker-not-a-model')
        script = ("import json,sys,time\nsys.stdin.buffer.readline()\n"
                  f"print({json.dumps(json.dumps(hello))},flush=True)\n"
                  "for i in range(200): print(json.dumps({'id':1,'seq':i+2,'kind':'flood'}),flush=True)\n"
                  "time.sleep(5)\n")
        worker = self.worker(command=[sys.executable, '-u', '-c', script])
        worker._start()
        worker.process.wait(timeout=3)
        worker.reader.join(timeout=2)
        self.assertFalse(worker.reader.is_alive())
        self.assertLessEqual(worker.inbox.qsize(), 64)

    def test_unsupported_version_and_capabilities_independently(self):
        from gateway.upstream.worker_wire import CAPABILITIES
        for version, capabilities in ((2, CAPABILITIES), (1, ['text'])):
            hello = dict(id=1, seq=1, kind='hello', version=version, capabilities=capabilities,
                         identity='owned-contract-worker-not-a-model')
            script = f"import time;print({json.dumps(json.dumps(hello))},flush=True);time.sleep(2)"
            worker = self.worker(command=[sys.executable, '-u', '-c', script], timeout=0.3)
            with self.assertRaises(WorkerUnavailable):
                list(worker.produce(self.request()))
            self.assertIsNotNone(worker.process.poll())


class BoundedTrace(unittest.TestCase):
    def test_rotation_concurrent_privacy_and_bound(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'trace.jsonl'
            tracers = [SanitizedTracer(path, max_bytes=1024, backups=2) for _ in range(3)]
            sensitive = 'Bearer super-private-file-contents\npassword=secret'
            def write(tracer):
                for _ in range(50):
                    tracer.record('tool_call_issued', tool_name=sensitive, model=sensitive, tool_call_id='call_1')
            threads = [threading.Thread(target=write, args=(tracer,)) for tracer in tracers]
            for thread in threads: thread.start()
            for thread in threads: thread.join()
            files = list(Path(directory).iterdir())
            self.assertEqual(len(files), 3)
            for file in files:
                self.assertLessEqual(file.stat().st_size, 1024)
                text = file.read_text()
                self.assertNotIn('super-private', text)
                for line in text.splitlines(): json.loads(line)
                if os.name != 'nt': self.assertEqual(file.stat().st_mode & 0o777, 0o600)

    def test_trace_failure_is_nonfatal(self):
        tracer = SanitizedTracer('/nonexistent-parent-owned-fixture/trace.jsonl')
        tracer.record('test', tool_name='Read')
        self.assertFalse(tracer.enabled)


    def test_retention_reduction_and_invalid_metadata_are_safe(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'trace.jsonl'
            tracer = SanitizedTracer(path, max_bytes=1024, backups=4)
            for _ in range(100):
                tracer.record('test', tool_name='Read', tool_count={'untrusted': 'not-a-number'})
            self.assertEqual(len(list(Path(directory).iterdir())), 5)
            reduced = SanitizedTracer(path, max_bytes=512, backups=1)
            reduced.record('test', tool_name='Read')
            files = list(Path(directory).iterdir())
            self.assertLessEqual(len(files), 2)
            for file in files:
                self.assertLessEqual(file.stat().st_size, 512)


class WorkerHTTP(unittest.TestCase):
    def setUp(self):
        self.gw, self.base = run_gateway('worker')
        self.addCleanup(stop_gateway, self.gw)

    def body(self, protocol, prompt, history=None):
        schema = READ_TOOL['input_schema']
        if protocol == 'anthropic':
            return '/v1/messages', dict(model='mock-claude-model', max_tokens=1024,
                tools=[READ_TOOL], messages=history or [{'role': 'user', 'content': prompt}])
        if protocol == 'chat':
            return '/v1/chat/completions', dict(model='mock-claude-model', tools=[{
                'type': 'function', 'function': {'name': 'Read', 'description': 'Read', 'parameters': schema}}],
                messages=history or [{'role': 'user', 'content': prompt}])
        return '/v1/responses', dict(model='mock-claude-model', store=False, tools=[{
            'type': 'function', 'name': 'Read', 'description': 'Read', 'parameters': schema}],
            input=history or [{'role': 'user', 'content': prompt}])

    def extract(self, protocol, reply):
        if protocol == 'anthropic':
            return [dict(id=b['id'], name=b['name'], args=b['input']) for b in tool_uses(reply)]
        if protocol == 'chat':
            return [dict(id=b['id'], name=b['function']['name'], args=json.loads(b['function']['arguments']))
                    for b in reply['choices'][0]['message'].get('tool_calls', [])]
        return [dict(id=b['call_id'], name=b['name'], args=json.loads(b['arguments']))
                for b in reply['output'] if b['type'] == 'function_call']

    def append(self, protocol, history, calls, values, error=False):
        if protocol == 'anthropic':
            return history + [{'role': 'assistant', 'content': [dict(type='tool_use', id=c['id'],
                    name=c['name'], input=c['args']) for c in calls]}, {'role': 'user', 'content': [
                    dict(type='tool_result', tool_use_id=c['id'], content=json.dumps(value), is_error=error)
                    for c, value in zip(calls, values)]}]
        if protocol == 'chat':
            return history + [{'role': 'assistant', 'content': None, 'tool_calls': [dict(type='function',
                    id=c['id'], function=dict(name=c['name'], arguments=json.dumps(c['args']))) for c in calls]}] + [
                    dict(role='tool', tool_call_id=c['id'], content=json.dumps(value), is_error=error)
                    for c, value in zip(calls, values)]
        return history + [dict(type='function_call', call_id=c['id'], name=c['name'],
                              arguments=json.dumps(c['args'])) for c in calls] + [
                    dict(type='function_call_output', call_id=c['id'], output=json.dumps(value), is_error=error)
                    for c, value in zip(calls, values)]

    def test_three_protocols_single_multi_sequential_and_error(self):
        for protocol in ('anthropic', 'chat', 'responses'):
            for prompt in ('CC-03 read file', 'CC-14 two independent reads', 'CC-08 sequential reads', 'CC-06 denied'):
                with self.subTest(protocol=protocol, prompt=prompt):
                    # CC-06 requires a fixture or Read; use CC-03 then error result.
                    instruction = 'CC-03 read file' if 'denied' in prompt else prompt
                    headers = {'x-claude-code-session-id': protocol + prompt}
                    path, body = self.body(protocol, instruction)
                    history = [{'role': 'user', 'content': instruction}]
                    status, reply = http('POST', self.base+path, body, headers=headers)
                    self.assertEqual(status, 200, reply)
                    calls = self.extract(protocol, reply)
                    self.assertEqual(len(calls), 2 if 'CC-14' in prompt else 1, reply)
                    fresh = secrets.token_hex(10)
                    values = [{'value': fresh} for _ in calls]
                    if 'CC-08' in prompt: values = [{'content': 'NEXT_FIXTURE=answer'}]
                    history = self.append(protocol, history, calls, values, error='denied' in prompt)
                    path, body = self.body(protocol, instruction, history)
                    status, reply = http('POST', self.base+path, body, headers=headers)
                    self.assertEqual(status, 200, reply)
                    if 'CC-08' in prompt:
                        next_calls = self.extract(protocol, reply)
                        self.assertEqual(len(next_calls), 1, reply)
                        self.assertEqual(next_calls[0]['args']['file_path'], 'lab-fixture-answer.txt')
                        history = self.append(protocol, history, next_calls, [{'value': fresh}])
                        path, body = self.body(protocol, instruction, history)
                        status, reply = http('POST', self.base+path, body, headers=headers)
                        self.assertEqual(status, 200, reply)
                    self.assertEqual(self.extract(protocol, reply), [], reply)
                    if 'denied' in prompt:
                        self.assertIn('failed/denied', json.dumps(reply))
                    else:
                        self.assertIn(fresh, json.dumps(reply))
                    # Same accepted results, same transcript: no second operation.
                    status, replay = http('POST', self.base+path, body, headers=headers)
                    self.assertEqual(status, 200, replay)
                    self.assertEqual(self.extract(protocol, replay), [], replay)

    def test_three_protocols_streaming_over_real_worker(self):
        for protocol in ('anthropic', 'chat', 'responses'):
            path, body = self.body(protocol, 'CC-02 stream')
            body['stream'] = True
            stream = SSEStream(self.base+path, body).read_all()
            self.assertEqual(stream.status, 200)
            self.assertIn(b'one', stream.raw)
            self.assertGreater(len(stream.frames), 4)
            stream.resp.close()
        self.assertIsNotNone(self.gw.impl.describe()['worker_pid'])

    def test_pending_history_does_not_reissue(self):
        path, body = self.body('anthropic', 'CC-03 read file')
        status, reply = http('POST', self.base+path, body)
        body['messages'].append({'role': 'assistant', 'content': reply['content']})
        status, replay = http('POST', self.base+path, body)
        self.assertEqual(status, 200)
        self.assertEqual(tool_uses(replay), [])
        self.assertIn('uncertain', json.dumps(replay))

    def test_lost_initial_response_is_not_reissued(self):
        path, body = self.body('anthropic', 'CC-03 read file')
        status, first = http('POST', self.base+path, body)
        self.assertEqual(len(tool_uses(first)), 1)
        status, retry = http('POST', self.base+path, body)
        self.assertEqual(status, 200)
        self.assertEqual(tool_uses(retry), [])
        self.assertIn('uncertain', json.dumps(retry))

    def test_explicit_sessions_isolate_identical_operations_and_results(self):
        path, body = self.body('anthropic', 'CC-03 read file')
        replies = []
        for session in ('client-one', 'client-two'):
            status, reply = http('POST', self.base+path, body,
                                 headers={'x-claude-code-session-id': session})
            self.assertEqual(status, 200)
            replies.append(tool_uses(reply)[0])
        self.assertNotEqual(replies[0]['id'], replies[1]['id'])
        calls = [dict(id=replies[0]['id'], name='Read', args=replies[0]['input'])]
        history = self.append('anthropic', body['messages'], calls, [{'value': 'one-only'}])
        _, follow = self.body('anthropic', '', history)
        status, rejection = http('POST', self.base+path, follow,
                                 headers={'x-claude-code-session-id': 'client-two'})
        self.assertNotEqual(status, 200)
        status, accepted = http('POST', self.base+path, follow,
                                headers={'x-claude-code-session-id': 'client-one'})
        self.assertEqual(status, 200)
        self.assertIn('one-only', json.dumps(accepted))

    def test_client_disconnect_cancels_actual_worker(self):
        path, body = self.body('anthropic', 'CC-12 cancel')
        body['stream'] = True
        stream = SSEStream(self.base+path, body)
        stream.read_until(lambda frame: frame[0] == 'content_block_delta')
        stream.resp.close()
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and (not self.gw.impl.failed or self.gw.impl.process.poll() is None):
            time.sleep(0.05)
        self.assertTrue(self.gw.impl.failed)
        self.assertIsNotNone(self.gw.impl.process.poll())

    def test_mcp_exactly_one_actual_fixture_invocation(self):
        import subprocess
        from .mcp_interop import SERVER, ENV
        with tempfile.TemporaryDirectory() as directory:
            audit = Path(directory)/'fixture-audit.jsonl'
            proc = subprocess.Popen([sys.executable, SERVER], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, text=True,
                                    env={**ENV, 'ARENA_FIXTURE_AUDIT_FILE': str(audit)})
            try:
                def rpc(method, params, number):
                    proc.stdin.write(json.dumps(dict(jsonrpc='2.0', id=number, method=method, params=params))+'\n')
                    proc.stdin.flush()
                    return json.loads(proc.stdout.readline())['result']
                rpc('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {},
                                  'clientInfo': {'name': 'owned-test-client', 'version': '1'}}, 1)
                descriptor = rpc('tools/list', {}, 2)['tools'][0]
                body = dict(model='mock-claude-model', max_tokens=1024,
                            messages=[{'role': 'user', 'content': 'CC-09 fixture_value'}], tools=[{
                                'name': descriptor['name'], 'input_schema': descriptor['inputSchema']}])
                status, reply = http('POST', self.base+'/v1/messages', body)
                self.assertEqual(status, 200, reply)
                call = tool_uses(reply)[0]
                result = rpc('tools/call', {'name': call['name'], 'arguments': call['input']}, 3)
                body['messages'] += [{'role': 'assistant', 'content': reply['content']},
                    {'role': 'user', 'content': [{'type': 'tool_result', 'tool_use_id': call['id'],
                                                'content': result['content'], 'is_error': result['isError']}]}]
                status, reply = http('POST', self.base+'/v1/messages', body)
                self.assertEqual(status, 200)
                self.assertEqual(tool_uses(reply), [])
                self.assertIn('42', json.dumps(reply))
                self.assertEqual(len(audit.read_text().splitlines()), 1)
                status, replay = http('POST', self.base+'/v1/messages', body)
                self.assertEqual(status, 200)
                self.assertEqual(tool_uses(replay), [])
                self.assertEqual(len(audit.read_text().splitlines()), 1)
            finally:
                proc.terminate()
                proc.communicate(timeout=3)

    def test_gateway_restart_rejects_old_tool_results(self):
        path, body = self.body('anthropic', 'CC-03 read file')
        _, reply = http('POST', self.base+path, body)
        call = tool_uses(reply)[0]
        body['messages'] += [{'role': 'assistant', 'content': reply['content']},
            {'role': 'user', 'content': [{'type': 'tool_result', 'tool_use_id': call['id'], 'content': 'old'}]}]
        second, base = run_gateway('worker')
        try:
            status, rejection = http('POST', base+path, body)
            self.assertNotEqual(status, 200)
            self.assertIsNone(second.impl.process)
        finally:
            stop_gateway(second)

    def test_fresh_instruction_repeating_arguments_is_legitimate(self):
        path, body = self.body('anthropic', 'CC-03 read file')
        _, reply = http('POST', self.base+path, body)
        first = tool_uses(reply)[0]
        body['messages'] += [{'role': 'assistant', 'content': reply['content']},
            {'role': 'user', 'content': [{'type': 'tool_result', 'tool_use_id': first['id'], 'content': 'done'}]}]
        _, reply = http('POST', self.base+path, body)
        body['messages'] += [{'role': 'assistant', 'content': reply['content']},
                             {'role': 'user', 'content': 'CC-03 read file again'}]
        status, reply = http('POST', self.base+path, body)
        self.assertEqual(status, 200)
        second = tool_uses(reply)[0]
        self.assertNotEqual(first['id'], second['id'])
        self.assertEqual(first['input']['file_path'], second['input']['file_path'])

    def test_streamed_tool_roundtrip_all_protocols(self):
        for protocol in ('anthropic', 'chat', 'responses'):
            path, body = self.body(protocol, 'CC-03 read file')
            headers = {'x-claude-code-session-id': 'stream-tool-' + protocol}
            body['stream'] = True
            stream = SSEStream(self.base+path, body, headers=headers).read_all()
            stream.resp.close()
            values = [json.loads(line[6:]) for line in stream.raw.decode().splitlines()
                      if line.startswith('data: ') and line[6:] != '[DONE]']
            if protocol == 'anthropic':
                block = next(v['content_block'] for v in values
                             if v.get('type') == 'content_block_start' and v['content_block']['type'] == 'tool_use')
                args = ''.join(v['delta']['partial_json'] for v in values
                               if v.get('type') == 'content_block_delta' and v['delta']['type'] == 'input_json_delta')
                call = dict(id=block['id'], name=block['name'], args=json.loads(args))
            elif protocol == 'chat':
                chunks = [c for v in values for choice in v.get('choices', [])
                          for c in choice.get('delta', {}).get('tool_calls', [])]
                call = dict(id=chunks[0]['id'], name=chunks[0]['function']['name'],
                            args=json.loads(''.join(c.get('function', {}).get('arguments', '') for c in chunks)))
            else:
                block = next(v['item'] for v in values if v.get('type') == 'response.output_item.done'
                             and v['item']['type'] == 'function_call')
                call = dict(id=block['call_id'], name=block['name'], args=json.loads(block['arguments']))
            fresh = secrets.token_hex(12)
            history = self.append(protocol, [{'role': 'user', 'content': 'CC-03 read file'}], [call], [{'value': fresh}])
            path, body = self.body(protocol, '', history)
            status, follow = http('POST', self.base+path, body, headers=headers)
            self.assertEqual(status, 200, follow)
            self.assertIn(fresh, json.dumps(follow))
            self.assertEqual(self.extract(protocol, follow), [])

    def test_admin_cancellation_all_protocols_reaps_worker(self):
        from .base import ADMIN
        for protocol in ('anthropic', 'chat', 'responses'):
            gw, base = run_gateway('worker')
            try:
                path, body = self.body(protocol, 'CC-12 cancel')
                body['stream'] = True
                stream = SSEStream(base+path, body)
                stream.read_until(lambda frame: 'starting long mock' in str(frame))
                turn = stream.headers['X-Gateway-Turn-Id']
                status, _ = http('POST', base+f'/v1/gateway/sessions/__stateless__/turns/{turn}/cancel', {}, token=ADMIN)
                self.assertEqual(status, 200)
                stream.read_all()
                stream.resp.close()
                deadline = time.monotonic()+3
                while time.monotonic() < deadline and gw.impl.process.poll() is None:
                    time.sleep(0.05)
                self.assertIsNotNone(gw.impl.process.poll())
            finally:
                stop_gateway(gw)

    def test_desktop_trailing_placeholder_continues_over_worker(self):
        """Phase 11 regression over the real worker pipe: trailing placeholder
        messages must not drop the current tool result."""
        for suffix in ([{'role': 'user', 'content': ''}], [{'role': 'user', 'content': []}]):
            # Fresh gateway per suffix: the first suffix accepts the result,
            # so reuse would be a replay, not a new continuation.
            gw, base = run_gateway('worker')
            try:
                path, body = self.body('anthropic', 'CC-03 read file')
                status, reply = http('POST', base+path, body)
                self.assertEqual(status, 200, reply)
                call = tool_uses(reply)[0]
                fresh = secrets.token_hex(10)
                history = [{'role': 'user', 'content': 'CC-03 read file'},
                           {'role': 'assistant', 'content': reply['content']},
                           {'role': 'user', 'content': [{'type': 'tool_result', 'tool_use_id': call['id'],
                                                        'content': json.dumps({'value': fresh})}]}] + suffix
                _, follow = self.body('anthropic', '', history)
                status, accepted = http('POST', base+path, follow)
                self.assertEqual(status, 200, accepted)
                self.assertIn(fresh, json.dumps(accepted))
                self.assertNotIn('existing tool chain', json.dumps(accepted))
            finally:
                stop_gateway(gw)
