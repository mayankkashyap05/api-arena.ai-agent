"""Project-owned harmless HTTP fixture for API Anything integration (Phase 4F).

This fixture exists ONLY to be called by the project's own API Anything
operation specs during integration tests. It:

  * binds 127.0.0.1 only (loopback enforced at bind time),
  * serves deterministic, harmless responses plus one deliberate error,
  * embeds a per-process startup nonce so a caller cannot pass by returning
    a hard-coded expected value,
  * optionally appends one sanitized JSONL record per received request
    (--request-log PATH): timestamp, method, path, query KEY NAMES only,
    body length and body SHA-256. Raw bodies and credentials are never
    logged; log failures never affect served responses.

It is not part of the gateway core and the gateway never imports it.
Run:  python3 fixtures/local_api/fixture_server.py [--port 0] [--request-log PATH]
The first stdout line is JSON: {"ok": true, "url": ..., "nonce": ..., "pid": ...}
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

START_NONCE = secrets.token_hex(6)
START_PID = os.getpid()
VALUES = {"answer": 42, "zero": 0}


class FixtureHandler(BaseHTTPRequestHandler):
    server_version = "arena-local-fixture/1.0"
    protocol_version = "HTTP/1.1"

    # ------------------------------------------------------------ plumbing
    def log_message(self, fmt, *args):  # silence default stderr access log
        pass

    def _record(self, body: bytes) -> None:
        path = os.environ.get("ARENA_LOCAL_FIXTURE_REQUEST_LOG", "")
        if not path:
            return
        from datetime import datetime, timezone
        event = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "method": self.command,
            "path": self.path.split("?", 1)[0],
            "query_keys": sorted(k for k in _query(self.path)),
            "body_bytes": len(body),
            "body_sha256": hashlib.sha256(body).hexdigest() if body else None,
        }
        try:
            with open(path, "a", encoding="utf-8") as stream:
                stream.write(json.dumps(event, sort_keys=True) + "\n")
        except OSError:
            pass  # evidence is best-effort; serving is not

    def _send(self, status: int, payload, content_type="application/json") -> None:
        if content_type == "application/json":
            data = json.dumps(payload).encode()
        else:
            data = payload if isinstance(payload, bytes) else str(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _read_body(self) -> bytes:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0:
            return b""
        return self.rfile.read(min(length, 64 * 1024))

    # ------------------------------------------------------------ routes
    def do_GET(self):
        self._record(b"")
        path, query = _split(self.path)
        if path == "/health":
            return self._send(200, {"ok": True, "service": "local-fixture",
                                    "nonce": START_NONCE, "pid": START_PID})
        if path == "/fixture/value":
            key = (query.get("key") or [""])[0]
            if key not in VALUES:
                return self._send(404, {"ok": False, "error": "unknown_key",
                                        "allowed": sorted(VALUES)})
            return self._send(200, {"ok": True, "key": key, "value": VALUES[key],
                                    "nonce": START_NONCE})
        if path == "/fixture/error":
            return self._send(500, {"ok": False, "error": "deliberate_failure",
                                    "detail": "error-propagation test endpoint"})
        if path == "/fixture/stream":
            # NDJSON delivered as one complete body. Tier-1 operations in API
            # Anything answer with a single JSON body; incremental SSE is a
            # documented limitation, not something this fixture pretends to
            # stream through.
            body = "".join(json.dumps(line) + "\n" for line in
                           ({"stream": "ndjson"}, {"nonce": START_NONCE}, {"done": True}))
            return self._send(200, body.encode(), content_type="application/x-ndjson")
        return self._send(404, {"ok": False, "error": "not_found", "path": path})

    def do_POST(self):
        body = self._read_body()
        self._record(body)
        path, _ = _split(self.path)
        if path == "/fixture/echo":
            try:
                parsed = json.loads(body or b"null")
            except json.JSONDecodeError:
                return self._send(400, {"ok": False, "error": "invalid_json_body"})
            return self._send(200, {"ok": True, "echoed": parsed, "nonce": START_NONCE})
        return self._send(404, {"ok": False, "error": "not_found", "path": path})


def _split(url: str):
    path, _, rest = url.partition("?")
    query: dict = {}
    if rest:
        for pair in rest.split("&"):
            key, _, value = pair.partition("=")
            query.setdefault(key, []).append(value)
    return path, query


def _query(url: str):
    return _split(url)[1]


class FixtureServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=0, help="TCP port (0 = ephemeral)")
    parser.add_argument("--request-log", default=os.environ.get("ARENA_LOCAL_FIXTURE_REQUEST_LOG", ""),
                        help="optional sanitized JSONL request log path")
    args = parser.parse_args()
    if args.request_log:
        os.environ["ARENA_LOCAL_FIXTURE_REQUEST_LOG"] = args.request_log
    server = FixtureServer(("127.0.0.1", args.port), FixtureHandler)
    port = server.server_address[1]
    print(json.dumps({"ok": True, "url": f"http://127.0.0.1:{port}",
                      "nonce": START_NONCE, "pid": START_PID}), flush=True)
    stop = threading.Event()

    import signal
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
    thread.start()
    try:
        while not stop.is_set():
            stop.wait(0.2)
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
