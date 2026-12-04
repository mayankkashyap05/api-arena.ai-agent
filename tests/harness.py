"""Test harness: boots a gateway on an ephemeral loopback port in-process,
records network egress via an audit hook, and provides HTTP + SSE helpers."""
from __future__ import annotations

import json
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from gateway.config import Config          # noqa: E402
from gateway.server import serve           # noqa: E402

TOKEN = "gtw_test_token_do_not_use_in_prod"

# ------------------------------------------------------------------ egress audit
EXTERNAL_CONNECTS = []


def _audit(event, args):
    if event == "socket.connect":
        sock, addr = args[0], args[1]
        try:
            host, port = addr[0], addr[1]
        except Exception:
            return
        if isinstance(host, str) and host not in ("127.0.0.1", "::1", "localhost"):
            EXTERNAL_CONNECTS.append((host, port))
        elif isinstance(host, bytes):
            EXTERNAL_CONNECTS.append((host.decode(errors="replace"), port))


_AUDIT_INSTALLED = False


def install_audit():
    """Record any outbound connect() to a non-loopback address in-process."""
    global _AUDIT_INSTALLED
    if not _AUDIT_INSTALLED:
        sys.addaudithook(_audit)
        _AUDIT_INSTALLED = True


# ------------------------------------------------------------------ gateway boot
class Running:
    def __init__(self, **cfg_overrides):
        self.cfg = Config(tokens=[TOKEN], port=0, **cfg_overrides)
        self.cfg.validate()
        self.gw = serve(self.cfg, quiet=True)
        # Client-disconnect artifacts (BrokenPipe) are expected in streaming and
        # negative tests; silence the default traceback printer.
        self.gw.server.handle_error = lambda request, client_address: None
        self.port = self.gw.server.server_address[1]
        self.thread = threading.Thread(target=self.gw.server.serve_forever, daemon=True)
        self.thread.start()
        for _ in range(50):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.02)

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def stop(self):
        try:
            self.gw.server.shutdown()
        finally:
            try:
                self.gw.server.server_close()
            except Exception:
                pass


def http(method, url, body=None, token=TOKEN, headers=None, timeout=20, raw=False):
    data = None
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    if headers:
        h.update(headers)
    if body is not None:
        data = body if isinstance(body, (bytes, str)) else json.dumps(body)
        if isinstance(data, str):
            data = data.encode()
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            payload = r.read()
            if raw:
                return r.status, dict(r.headers), payload
            try:
                return r.status, json.loads(payload) if payload else None
            except json.JSONDecodeError:
                return r.status, payload
    except urllib.error.HTTPError as e:
        payload = e.read()
        try:
            parsed = json.loads(payload) if payload else None
        except json.JSONDecodeError:
            parsed = payload
        return e.code, parsed


class SSEStream:
    """Read an SSE stream from a live connection, timestamping every frame.
    Heartbeat (comment) frames are recorded with event name 'comment'."""

    def __init__(self, url, body, token=TOKEN, headers=None, timeout=30):
        h = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
        if headers:
            h.update(headers)
        self.req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=h, method="POST")
        self.started = time.monotonic()
        self.resp = urllib.request.urlopen(self.req, timeout=timeout)
        self.status = self.resp.status
        self.headers = dict(self.resp.headers)
        self.frames = []      # (t_seconds, event_name, data_dict_or_text, raw_bytes)
        self.raw = b""

    def read_all(self):
        buf = b""
        while True:
            chunk = self.resp.readline()
            if not chunk:
                break
            self.raw += chunk
            buf += chunk
            if buf.endswith(b"\n\n"):
                t = time.monotonic() - self.started
                self.frames.append((t, *_parse_frame(buf)))
                buf = b""
        return self

    def events_all(self):
        """Event names including heartbeat comments as 'comment'."""

    def read_until(self, predicate, max_frames=10000):
        buf = b""
        for _ in range(max_frames):
            chunk = self.resp.readline()
            if not chunk:
                break
            self.raw += chunk
            buf += chunk
            if buf.endswith(b"\n\n"):
                t = time.monotonic() - self.started
                fr = _parse_frame(buf)
                self.frames.append((t, *fr))
                buf = b""
                if predicate(fr):
                    break
        return self

    def close(self):
        try:
            self.resp.close()
        except Exception:
            pass

    def events(self):
        return [f[1] or "message" for f in self.frames]

    def datas(self):
        return [f[2] for f in self.frames]


def _parse_frame(raw: bytes):
    text = raw.decode("utf-8", errors="strict")
    event = None
    data_lines = []
    is_comment = False
    for line in text.split("\n"):
        if not line:
            continue
        if line.startswith(":"):
            is_comment = True
            continue
        if line.startswith("event:"):
            event = line[6:].strip()
        elif line.startswith("data:"):
            data_lines.append(line[5:].lstrip())
    payload = "\n".join(data_lines)
    if payload == "[DONE]":
        return (event or "message", "[DONE]", raw)
    if not payload:
        return (event or ("comment" if is_comment else "message"), None, raw)
    try:
        return (event or "message", json.loads(payload), raw)
    except json.JSONDecodeError:
        return (event or "message", payload, raw)
