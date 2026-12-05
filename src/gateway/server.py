"""Loopback HTTP gateway (Phase 4A hardened).

Surfaces: Anthropic Messages, OpenAI Chat Completions, OpenAI Responses.
Upstream: project-owned deterministic adapter ("mock" | "lab"); "none" returns
an explicit 503 and never falls back to another provider.

Correction map (see docs/phase4a-changes.md):
  4A-A  lab profile driven by client tools (upstream/lab.py)
  4A-B  documented session id only; stateless correlation otherwise (state.py)
  4A-C  replay-aware idempotency (state.submit_result)
  4A-D  gated tool streaming (streaming.GatedToolStream)
  4A-E  unified cancellation (Gateway.cancel_turn + disconnect watcher)
  4A-F  portability (tests/config/tokens)
  4A-11 request-body hardening, bounded threads, admin isolation
"""
from __future__ import annotations

import json
import hashlib
import os
import secrets
import select
import socket as _socket
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional
from urllib.parse import urlparse

from . import __version__
from .auth import Authenticator, redact
from .config import Config
from .errors import (
    GatewayError, anthropic_error_payload, bad_json, body_too_large,
    openai_error_payload, unknown_route, upstream_unavailable,
)
from .lifecycle import TurnRegistry
from .protocols import anthropic as p_anthropic
from .protocols import openai_chat as p_chat
from .protocols import openai_responses as p_resp
from .registry import Registry, ValidationFailure
from .state import Store
from .streaming import BoundedQueue, GatedToolStream, ping_frame
from .tracing import SanitizedTracer, result_digest

END = object()  # end-of-stream sentinel (never None: None means idle tick)
from .upstream import LabUpstream, MockUpstream
from .upstream.base import ToolResultEnvelope, UpstreamRequest


def session_id_from(headers: dict) -> Optional[str]:
    """Documented session identifier only (4A-B).

    Claude Code's gateway docs define `x-claude-code-session-id`. We use exactly
    that and nothing else. Without it, results are correlated statelessly by
    call id; no custom client header is ever required for ordinary requests.
    """
    sid = headers.get("x-claude-code-session-id")
    if sid and (len(sid) > 200 or sid == "__stateless__"):
        raise GatewayError("invalid_session_id", "invalid Claude Code session identifier", 400)
    return sid or None


def result_payload(content) -> dict:
    if isinstance(content, str):
        try:
            parsed = json.loads(content)
            return parsed if isinstance(parsed, dict) else {"content": parsed}
        except Exception:
            return {"content": content}
    if isinstance(content, list):
        text = "".join(b.get("text", "") for b in content if isinstance(b, dict))
        return result_payload(text)
    return {"content": content}


class Gateway:
    def __init__(self, cfg: Config, quiet: bool = True, upstream: Optional[str] = None) -> None:
        self.cfg = cfg
        self.cfg.validate()
        self.store = Store(ttl_seconds=cfg.session_ttl_seconds, max_sessions=cfg.max_sessions,
                           turn_retention_seconds=cfg.turn_retention_seconds)
        self.auth = Authenticator(cfg.tokens)
        self.admin_auth = Authenticator(cfg.admin_tokens) if cfg.admin_tokens else None
        self.quiet = quiet
        self.active = TurnRegistry()
        self.tracer = SanitizedTracer.from_environment()
        name = upstream or cfg.upstream
        self.upstream_name = name
        if name == "mock":
            self.impl = MockUpstream()
        elif name == "lab":
            self.impl = LabUpstream()
        elif name == "worker":
            from .upstream.worker import WorkerUpstream
            self.impl = WorkerUpstream(session_ttl=cfg.session_ttl_seconds, max_sessions=cfg.max_sessions,
                                       tracer=self.tracer)
        else:
            self.impl = None
        self.server: Optional[ThreadingHTTPServer] = None
        self._stop = threading.Event()
        threading.Thread(target=self._purge_loop, args=(self._stop,), daemon=True).start()

    # ------------------------------------------------------------------ utils
    def log(self, msg: str) -> None:
        """Sanitized operational log: never request/response bodies, never credentials.

        Written through the `logging` module so a host (or a test run) can capture it;
        `audit=True` lines are also printed when not quiet so operators see traffic.
        """
        import logging
        text = redact(f"[gateway] {msg}", self.cfg.tokens + self.cfg.admin_tokens)
        logging.getLogger("gateway").info(text)
        if not self.quiet:
            print(text, flush=True)

    def trace(self, event: str, *, request_id: str = "", session_id: str = "", **fields) -> None:
        """Write only allowlisted, sanitized lifecycle metadata when enabled."""
        if not self.tracer.enabled:
            return
        if session_id:
            fields["session_hash"] = self.tracer.session_hash(session_id)
        if request_id:
            fields["request_id"] = request_id
        self.tracer.record(event, **fields)

    def upstream(self):
        if self.impl is None:
            raise upstream_unavailable()
        return self.impl

    def stats(self) -> dict:
        return {"active_turns": self.active.count(), **self.store.stats()}

    def _purge_loop(self, stop: threading.Event) -> None:
        while not stop.wait(5.0):
            try:
                self.store.purge_expired()
            except Exception:
                pass

    def make_request(self, pr, turn, session, history, current) -> UpstreamRequest:
        tools = []
        for t in pr.tools:
            fn = t.get("function", t)
            tools.append({"name": fn.get("name"),
                          "description": fn.get("description", ""),
                          "input_schema": fn.get("input_schema") or fn.get("parameters") or {}})
        import secrets as _s
        return UpstreamRequest(model=pr.model, system=pr.system, messages=pr.messages, tools=tools,
                               tool_choice=pr.tool_choice, tool_results=current,
                               # `_scenario` is a TEST-ONLY selector honored solely by the
                               # `mock` fixture adapter; the lab profile never reads it (4A-A).
                               history_tool_results=history, scenario=pr.scenario,
                               session_id=(hashlib.sha256(
                                   repr((session.session_id, turn.client_scope)).encode()).hexdigest()
                                   if self.upstream_name == 'worker' else session.session_id), turn_id=turn.turn_id,
                               nonce=_s.token_hex(8))

    # -------------------------------------------------- unified cancellation
    def cancel_turn(self, session_id: str, turn_id: str, reason: str) -> bool:
        self.log(f"cancel_turn turn={turn_id} session={session_id} reason={reason}")
        found = False
        at = self.active.get(turn_id)
        request_id = at.request_id if at is not None else ""
        if at is not None and at.session_id == session_id:
            found = True
            at.cancelled = True
            at.cancel_reason = reason
            at.event.set()
            at.queue.cancel()
        try:
            session = self.store.get_session(session_id, create=False)
        except GatewayError:
            session = None
        if session is not None:
            try:
                cancelled = self.store.cancel_turn(session, turn_id, reason, idempotent=True)
                found = found or cancelled is not None
            except GatewayError:
                pass
        self.trace("turn_cancelled", request_id=request_id, session_id=session_id,
                   cancelled=True, terminal_outcome="cancelled")
        return found

    def watch_disconnect(self, turn_id: str, session_id: str, conn) -> None:
        """Cancel on a client gone *mid-stream*.

        A clean EOF after the terminal frame (message_stop / [DONE] /
        response.completed) is the normal end of an HTTP exchange, not a
        disconnect — clients like Claude Code close the socket immediately.
        Treating that EOF as a cancel would mark freshly issued tool calls as
        CANCELLED and make every continuation arrive as late_result_after_cancel.
        """
        while True:
            at = self.active.get(turn_id)
            if at is None or at.completed:
                return
            try:
                r, _, _ = select.select([conn], [], [], 0.25)
                if r and conn.recv(1, _socket.MSG_PEEK) == b"":
                    if not (self.active.get(turn_id) or at).completed:
                        self.cancel_turn(session_id, turn_id, "client disconnect")
                    return
            except (OSError, ValueError):
                if not at.completed:
                    self.cancel_turn(session_id, turn_id, "client disconnect")
                return


class BoundedServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def server_bind(self):
        if os.name == "nt":
            self.allow_reuse_address = False
            self.socket.setsockopt(_socket.SOL_SOCKET, _socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def __init__(self, addr, handler, max_concurrent: int = 64, per_connection_timeout: float = 30.0):
        self._sem = threading.BoundedSemaphore(max_concurrent)
        self.per_connection_timeout = per_connection_timeout
        super().__init__(addr, handler)

    def process_request(self, request, client_address):
        if not self._sem.acquire(blocking=False):
            self._reject_overload(request)
            return
        try:
            try:
                request.settimeout(self.per_connection_timeout)
            except OSError:
                pass
            super().process_request(request, client_address)
        except Exception:
            self._sem.release()
            raise

    def _reject_overload(self, request):
        try:
            deadline = time.monotonic() + 0.08
            request.settimeout(0.04)
            remaining = 8192
            try:
                remaining -= len(request.recv(remaining))
            except TimeoutError:
                pass
            request.settimeout(max(0.001, deadline - time.monotonic()))
            request.sendall(b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            request.shutdown(_socket.SHUT_WR)
            # An immediate close with unread request bytes can reset TCP on
            # Windows and discard the 503. Limit the drain on the accept thread.
            while remaining:
                wait = deadline - time.monotonic()
                if wait <= 0:
                    break
                request.settimeout(wait)
                data = request.recv(remaining)
                if not data:
                    break
                remaining -= len(data)
        except OSError:
            pass
        finally:
            self.close_request(request)

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._sem.release()


def make_handler(gw: Gateway):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "phase4a-gateway-lab"

        def log_message(self, fmt, *args):
            gw.log(f"{self.address_string()} {fmt % args}")

        def _hdrs(self) -> dict:
            return {k.lower(): v for k, v in self.headers.items()}

        # ---------------------------------------------------------- responses
        def _json(self, obj, status=200, headers=None):
            data = json.dumps(obj).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _err(self, err: GatewayError, proto="anthropic"):
            payload = anthropic_error_payload(err) if proto == "anthropic" else openai_error_payload(err)
            data = json.dumps(payload).encode()
            self.send_response(err.status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            if err.status in (400, 401, 408, 413, 431):
                self.send_header("Connection", "close")
            self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _proto_for(self, path: str) -> str:
            return "anthropic" if path.startswith("/v1/messages") else "openai"

        # ----------------------------------------------------- body intake
        def _read_exact(self, n: int, deadline: float) -> bytes:
            chunks, remaining = [], n
            while remaining > 0:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise GatewayError("request_timeout", "request body not received in time", 408)
                try:
                    self.connection.settimeout(max(0.05, left))
                    chunk = self.rfile.read(min(65536, remaining))
                except _socket.timeout:
                    raise GatewayError("request_timeout", "request body not received in time", 408)
                if not chunk:
                    raise bad_json()
                chunks.append(chunk)
                remaining -= len(chunk)
            return b"".join(chunks)

        def _drain(self, n: int) -> None:
            deadline = time.monotonic() + 3.0
            while n > 0 and time.monotonic() < deadline:
                try:
                    self.connection.settimeout(max(0.05, deadline - time.monotonic()))
                    chunk = self.rfile.read(min(65536, n))
                except (_socket.timeout, OSError):
                    return
                if not chunk:
                    return
                n -= len(chunk)

        def _read_body(self) -> bytes:
            if (self.headers.get("Transfer-Encoding") or "").strip():
                raise GatewayError("unsupported_transfer_encoding",
                                   "Transfer-Encoding is not supported; send Content-Length", 400)
            values = self.headers.get_all("Content-Length") or []
            if len(values) != 1:
                raise GatewayError("invalid_content_length", "exactly one Content-Length is required", 400)
            raw = values[0].strip()
            if not raw.isdigit():
                raise GatewayError("invalid_content_length",
                                   f"Content-Length {raw!r} is not a non-negative integer", 400)
            n = int(raw)
            if n > gw.cfg.max_body_bytes:
                self._drain(min(n, 8 * 1024 * 1024))
                raise body_too_large(gw.cfg.max_body_bytes)
            if n == 0:
                return b""
            data = self._read_exact(n, time.monotonic() + gw.cfg.request_body_timeout_seconds)
            try:
                data.decode("utf-8")
            except UnicodeDecodeError:
                raise GatewayError("invalid_utf8", "request body is not valid UTF-8", 400)
            return data

        def _json_body(self):
            raw = self._read_body()
            if not raw:
                raise bad_json()
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                raise bad_json()

        # --------------------------------------------------------------- auth
        def _require(self, admin: bool = False):
            if admin:
                if gw.admin_auth is None:
                    raise GatewayError("admin_disabled",
                                       "administrative routes are disabled on this gateway", 404)
                return gw.admin_auth.check(self._hdrs())
            return gw.auth.check(self._hdrs())

        # --------------------------------------------------------------- HEAD
        def do_HEAD(self):
            path = urlparse(self.path).path
            self.send_response(200 if path == "/api/hello" else 404)
            self.send_header("Content-Length", "0")
            self.end_headers()

        # ---------------------------------------------------------------- GET
        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/health":
                return self._json({"ok": True, "gateway": __version__, "is_mock": gw.impl is not None,
                                   "arena_upstream_status": "ARENA_UPSTREAM_BLOCKED",
                                   "upstream": gw.impl.describe() if gw.impl else {
                                       "adapter": "none", "available": False, "is_real_model": False},
                                   **gw.stats(),
                                   "limits": {"max_body_bytes": gw.cfg.max_body_bytes,
                                              "max_tool_arg_bytes": gw.cfg.max_tool_arg_bytes,
                                              "queue_max": gw.cfg.queue_max,
                                              "heartbeat_ms": gw.cfg.heartbeat_ms}})
            if path == "/v1/models":
                try:
                    gw.auth.check(self._hdrs())
                except GatewayError as e:
                    return self._err(e, "openai")
                return self._json({"object": "list",
                                   "data": [{"id": m, "object": "model", "owned_by": "phase4a-gateway-lab"}
                                            for m in gw.cfg.models]})
            if path.startswith("/v1/responses/"):
                return self._err(GatewayError("unsupported_feature",
                                              "response retrieval is not implemented", 400), "openai")
            return self._err(unknown_route(path), "openai")

        # --------------------------------------------------------------- POST
        def do_POST(self):
            path = urlparse(self.path).path
            self._trace_request_id = secrets.token_hex(8)
            proto = self._proto_for(path)
            is_admin = path.startswith("/v1/gateway/")
            try:
                self.credential_scope = self._require(admin=is_admin)
                if path.startswith("/v1/messages/count_tokens"):
                    return self._json({"input_tokens": p_anthropic.count_tokens_estimate(self._json_body())})
                if path.startswith("/v1/messages"):
                    return self._messages()
                if path.startswith("/v1/chat/completions"):
                    return self._chat()
                if path.startswith("/v1/responses"):
                    return self._responses()
                if is_admin:
                    return self._admin(path)
                return self._err(unknown_route(path), "openai")
            except GatewayError as e:
                gw.trace("request_rejected", request_id=self._trace_request_id,
                         terminal_outcome="http_error", error_code=e.code)
                return self._err(e, proto)
            except (BrokenPipeError, ConnectionResetError):
                return
            except Exception as e:
                gw.trace("request_rejected", request_id=self._trace_request_id,
                         terminal_outcome="internal_error", error_code="internal_error")
                gw.log(f"unhandled: {e}\n{traceback.format_exc(limit=4)}")
                return self._err(GatewayError("internal_error", "internal gateway error", 500), proto)

        # -------------------------------------------------------------- admin
        def _admin(self, path: str):
            parts = path.strip("/").split("/")
            if len(parts) == 4 and parts[3] == "purge":
                self._json_body()
                return self._json({"purged": gw.store.purge_expired()})
            if len(parts) >= 5 and parts[2] == "sessions":
                sid = parts[3]
                if parts[4] == "cancel":
                    body = self._json_body()
                    turns = [a.turn_id for a in gw.active.for_session(sid)]
                    if body.get("turn_id"):
                        turns = [body["turn_id"]]
                    for tid in turns:
                        gw.cancel_turn(sid, tid, "admin cancel")
                    return self._json({"cancelled": turns})
                if len(parts) >= 7 and parts[4] == "turns":
                    tid = parts[5]
                    if parts[6] == "cancel":
                        self._json_body()
                        gw.cancel_turn(sid, tid, "admin cancel")
                        return self._json({"turn_id": tid, "status": "cancelled"})
                    if len(parts) >= 9 and parts[6] == "calls" and parts[8] == "deny":
                        body = self._json_body()
                        session = gw.store.get_session(sid, create=False)
                        call = gw.store.deny_call(session, parts[7], body.get("reason", "client denied"))
                        return self._json({"denied": call.call_id, "state": call.state})
            return self._err(unknown_route(path), "openai")

        # ------------------------------------------------ shared turn plumbing
        def _intake_results(self, session, results, client_scope, evidence):
            """Validate and label results using the registered calls.

            Returns (history, current): `history` holds every submitted result
            in transcript order; `current` holds only results newly accepted by
            this request (replayed==False). Position in the message list must
            not decide continuation: native clients may append placeholder or
            instruction messages after tool results, and may split results
            across several trailing user messages. Newly-accepted is the only
            position-independent definition of "the current hop".
            """
            history = []
            current = []
            for r, context in zip(results, evidence, strict=True):
                call_id = r.get("tool_use_id")
                if not isinstance(call_id, str) or not call_id:
                    raise GatewayError("invalid_result", "tool_result requires tool_use_id", 400)
                payload = result_payload(r.get("content"))
                if len(json.dumps(payload).encode()) > gw.cfg.max_result_bytes:
                    raise GatewayError("result_too_large", "tool result exceeds size limit", 413)
                is_error = bool(r.get("is_error"))
                try:
                    call, replayed = gw.store.submit_result(
                        session, call_id, payload, is_error,
                        client_scope=client_scope, evidence=context,
                    )
                except GatewayError as error:
                    gw.trace("tool_result_rejected", request_id=self._trace_request_id,
                             session_id=session.session_id, tool_call_id=call_id,
                             result_accepted=False, result_is_error=is_error,
                             result_hash=result_digest(payload, is_error), error_code=error.code)
                    raise
                gw.trace("tool_result_accepted", request_id=self._trace_request_id,
                         session_id=session.session_id, tool_call_id=call_id,
                         tool_name=call.name, result_accepted=True, result_is_error=is_error,
                         result_hash=result_digest(payload, is_error), replayed=replayed)
                envelope = ToolResultEnvelope(call_id, call.name, payload, is_error)
                history.append(envelope)
                if not replayed:
                    current.append(envelope)
            return history, current

        def _begin(self, pr, tools_loader):
            reg = Registry()
            try:
                reg.load(pr.tools, tools_loader)
            except ValidationFailure as f:
                gw.trace("client_tool_schemas", request_id=self._trace_request_id,
                         schema_validation="invalid", error_code="invalid_tool_schema")
                raise GatewayError("invalid_tool_schema", str(f), 400)
            gw.trace("client_tool_schemas", request_id=self._trace_request_id,
                     schema_validation="valid", tool_count=len(pr.tools))
            sid = session_id_from(self._hdrs())
            session = gw.store.get_session(sid, create=True)
            transcript, evidence = None, [None] * len(pr.tool_results)
            if not sid and tools_loader == "anthropic":
                transcript, evidence = p_anthropic.transcript_context(pr.messages)
            client_scope = (self.credential_scope, tools_loader, pr.model)
            if tools_loader == "anthropic" and gw.tracer.enabled:
                self._trace_message_shape(pr.messages, session.session_id)
            history, current = self._intake_results(session, pr.tool_results, client_scope, evidence)
            turn = gw.store.start_turn(session, pr.model, client_scope=client_scope, transcript=transcript)
            req = gw.make_request(pr, turn, session, history, current)
            turn.trace_request_id = self._trace_request_id
            turn.trace_model = pr.model
            turn.trace_session_id = session.session_id
            scenario = None
            if gw.upstream_name == "lab":
                from .upstream.lab import _last_user_text, _pick_scenario
                latest_prompt = ""
                for message in reversed(pr.messages):
                    if message.get("role") != "user":
                        continue
                    blocks = message.get("content") if isinstance(message.get("content"), list) else []
                    if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in blocks):
                        continue
                    latest_prompt = _last_user_text([message])
                    if latest_prompt:
                        break
                scenario = _pick_scenario(latest_prompt) if latest_prompt else None
            gw.trace("request_started", request_id=self._trace_request_id,
                     session_id=session.session_id, model=pr.model, streaming=pr.stream,
                     scenario=scenario, tool_count=len(pr.tools), turn_id=turn.turn_id,
                     current_result_count=len(current), history_result_count=len(history))
            return reg, session, turn, req

        def _trace_message_shape(self, messages, session_id):
            fields = {"request_id": self._trace_request_id, "session_id": session_id,
                      "message_count": len(messages)}
            for index in sorted(set(range(min(len(messages), 8))) |
                                set(range(max(0, len(messages) - 24), len(messages)))):
                message = messages[index]
                blocks = message.get("content")
                types = ([block.get("type") if isinstance(block, dict) else "other"
                          for block in blocks[:64]] if isinstance(blocks, list)
                         else ["string" if isinstance(blocks, str) else "empty"])
                gw.trace("message_shape", **fields, message_index=index, role=message.get("role"),
                         block_count=len(blocks) if isinstance(blocks, list) else 0,
                         block_types=types)
                if not isinstance(blocks, list):
                    continue
                for position, block in enumerate(blocks[:64]):
                    if not isinstance(block, dict) or block.get("type") not in ("tool_use", "tool_result"):
                        continue
                    is_result = block["type"] == "tool_result"
                    identifier = block.get("tool_use_id" if is_result else "id")
                    gw.trace("message_tool_result" if is_result else "message_tool_use", **fields,
                             message_index=index, block_index=position,
                             tool_call_id=identifier if isinstance(identifier, str) else None,
                             result_is_error=bool(block.get("is_error")) if is_result else None)

        def _validate_for(self, reg, req, session):
            def validate_for_trace(name, args):
                result = reg.validate_arguments(name, args, gw.cfg.max_tool_arg_bytes)
                gw.trace("tool_schema_validation", request_id=self._trace_request_id,
                         session_id=session.session_id, model=req.model, tool_name=name,
                         schema_validation="valid" if result[0] else "invalid")
                return result
            return validate_for_trace

        def _stream(self, req, turn, session, reg, encoder):
            """Run producer -> gate -> encoder -> queue -> writer with unified cancel."""
            q = BoundedQueue(gw.cfg.queue_max)
            ev = req.cancel_event
            gw.active.add(turn.turn_id, session.session_id, ev, q,
                          request_id=getattr(turn, "trace_request_id", ""))
            threading.Thread(target=gw.watch_disconnect,
                             args=(turn.turn_id, session.session_id, self.connection), daemon=True).start()

            def register(call_ev):
                try:
                    gw.store.register_call(turn, call_ev.call_id, call_ev.name, call_ev.arguments, awaiting=True)
                    gw.trace("tool_call_issued", request_id=self._trace_request_id,
                             session_id=session.session_id, model=req.model,
                             tool_name=call_ev.name, tool_call_id=call_ev.call_id)
                except GatewayError:
                    pass

            def producer():
                terminated = 0
                try:
                    events = GatedToolStream(gw.upstream().produce(req),
                                             self._validate_for(reg, req, session), gw.cfg.max_tool_arg_bytes)
                    for frame in encoder(events, register):
                        if ev.is_set() or q.cancelled:
                            # allow only the encoder's short termination sequence
                            terminated += 1
                            if terminated <= 8:
                                q.force_put(frame)
                            if terminated >= 8:
                                break
                            continue
                        if not q.put(frame):
                            break
                except Exception as e:
                    gw.log(f"producer exception: {e}")
                    try:
                        for frame in encoder.failure_frame(str(e)):
                            q.force_put(frame)
                    except Exception:
                        pass
                finally:
                    q.force_put(END)
                    q.close()

            t = threading.Thread(target=producer, daemon=True)
            t.start()
            try:
                self._write_stream(q, ev, turn, session)
            finally:
                gw.active.drop(turn.turn_id)
                gw.store.finish_turn(turn)

        def _write_stream(self, q, ev, turn, session):
            last = time.monotonic()
            start = last
            ended_cleanly = False
            while True:
                if time.monotonic() - start > gw.cfg.stream_max_seconds:
                    gw.cancel_turn(session.session_id, turn.turn_id, "stream timeout")
                    break
                item = q.get(timeout=0.05)
                if item is None:
                    if q.closed and q.qsize() == 0 and ev.is_set():
                        break
                    if time.monotonic() - last > gw.cfg.heartbeat_ms / 1000.0:
                        try:
                            self.wfile.write(ping_frame())
                            self.wfile.flush()
                            last = time.monotonic()
                        except (BrokenPipeError, ConnectionResetError):
                            gw.cancel_turn(session.session_id, turn.turn_id, "heartbeat write failed")
                            break
                    continue
                if item is END:
                    ended_cleanly = True
                    break
                try:
                    self.wfile.write(item)
                    self.wfile.flush()
                    last = time.monotonic()
                except (BrokenPipeError, ConnectionResetError):
                    gw.cancel_turn(session.session_id, turn.turn_id, "client write failed")
                    break
            if ended_cleanly:
                # the terminal frame is on the wire: retiring this turn must not
                # cancel calls the client is expected to answer next request
                gw.active.mark_completed(turn.turn_id)
            outcome = "cancelled" if turn.cancelled else (
                "tool_use" if ended_cleanly and turn.calls else
                "completed" if ended_cleanly else "disconnected")
            gw.trace("turn_terminal", request_id=getattr(turn, "trace_request_id", ""),
                     session_id=session.session_id, model=getattr(turn, "trace_model", ""),
                     cancelled=turn.cancelled, terminal_outcome=outcome)

        # --------------------------------------------------- Anthropic surface
        def _messages(self):
            body = self._json_body()
            pr = p_anthropic.parse(body)
            reg, session, turn, req = self._begin(pr, "anthropic")
            turn_id = turn.turn_id
            message_id = f"msg_{turn_id[-12:]}"
            if not pr.stream:
                try:
                    events = GatedToolStream(gw.upstream().produce(req),
                                             self._validate_for(reg, req, session), gw.cfg.max_tool_arg_bytes)

                    def on_tool_use(e):
                        try:
                            gw.store.register_call(turn, e.call_id, e.name, e.arguments, awaiting=True)
                            gw.trace("tool_call_issued", request_id=self._trace_request_id,
                                     session_id=session.session_id, model=pr.model,
                                     tool_name=e.name, tool_call_id=e.call_id)
                        except GatewayError:
                            pass

                    obj = p_anthropic.nonstream(events, pr.model, message_id, on_tool_use=on_tool_use)
                    gw.trace("turn_terminal", request_id=self._trace_request_id,
                             session_id=session.session_id, model=pr.model, streaming=False,
                             terminal_outcome=obj.get("stop_reason", "completed"))
                    return self._json(obj, headers={"X-Gateway-Turn-Id": turn_id,
                                                    "X-Gateway-Session-Id": session.session_id})
                finally:
                    gw.store.finish_turn(turn)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.send_header("X-Gateway-Turn-Id", turn_id)
            self.send_header("X-Gateway-Session-Id", session.session_id)
            self.end_headers()
            self._stream(req, turn, session, reg, p_anthropic.FrameEncoder(pr.model, message_id))

        # ------------------------------------------------------- OpenAI Chat
        def _chat(self):
            body = self._json_body()
            pr = p_chat.parse(body)
            reg, session, turn, req = self._begin(pr, "openai")
            cid = f"chatcmpl_{turn.turn_id[-12:]}"
            if not pr.stream:
                try:
                    events = GatedToolStream(gw.upstream().produce(req),
                                             self._validate_for(reg, req, session), gw.cfg.max_tool_arg_bytes)

                    def on_tool_use(e):
                        try:
                            gw.store.register_call(turn, e.call_id, e.name, e.arguments, awaiting=True)
                            gw.trace("tool_call_issued", request_id=self._trace_request_id,
                                     session_id=session.session_id, model=pr.model,
                                     tool_name=e.name, tool_call_id=e.call_id)
                        except GatewayError:
                            pass

                    obj = p_chat.nonstream(events, pr.model, cid, on_tool_use=on_tool_use)
                    gw.trace("turn_terminal", request_id=self._trace_request_id,
                             session_id=session.session_id, model=pr.model, streaming=False,
                             terminal_outcome=obj.get("choices", [{}])[0].get("finish_reason", "completed"))
                    return self._json(obj, headers={"X-Gateway-Turn-Id": turn.turn_id,
                                                    "X-Gateway-Session-Id": session.session_id})
                finally:
                    gw.store.finish_turn(turn)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.send_header("X-Gateway-Turn-Id", turn.turn_id)
            self.send_header("X-Gateway-Session-Id", session.session_id)
            self.end_headers()
            self._stream(req, turn, session, reg, p_chat.FrameEncoder(pr.model, cid))

        # --------------------------------------------------- OpenAI Responses
        def _responses(self):
            body = self._json_body()
            pr = p_resp.parse(body)
            reg, session, turn, req = self._begin(pr, "openai")
            rid = f"resp_{turn.turn_id[-12:]}"
            omid = f"msg_{turn.turn_id[-9:]}"
            if not pr.stream:
                try:
                    events = GatedToolStream(gw.upstream().produce(req),
                                             self._validate_for(reg, req, session), gw.cfg.max_tool_arg_bytes)

                    def on_tool_use(e):
                        try:
                            gw.store.register_call(turn, e.call_id, e.name, e.arguments, awaiting=True)
                            gw.trace("tool_call_issued", request_id=self._trace_request_id,
                                     session_id=session.session_id, model=pr.model,
                                     tool_name=e.name, tool_call_id=e.call_id)
                        except GatewayError:
                            pass

                    obj = p_resp.nonstream(events, pr.model, rid, omid, on_tool_use=on_tool_use)
                    gw.trace("turn_terminal", request_id=self._trace_request_id,
                             session_id=session.session_id, model=pr.model, streaming=False,
                             terminal_outcome=obj.get("status", "completed"))
                    return self._json(obj, headers={"X-Gateway-Turn-Id": turn.turn_id,
                                                    "X-Gateway-Session-Id": session.session_id})
                finally:
                    gw.store.finish_turn(turn)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.send_header("X-Gateway-Turn-Id", turn.turn_id)
            self.send_header("X-Gateway-Session-Id", session.session_id)
            self.end_headers()
            self._stream(req, turn, session, reg, p_resp.FrameEncoder(pr.model, rid, omid))

    return Handler


def serve(cfg: Config, quiet: bool = True) -> Gateway:
    gw = Gateway(cfg, quiet=quiet)
    httpd = BoundedServer((cfg.host, cfg.port), make_handler(gw),
                          max_concurrent=cfg.max_concurrent,
                          per_connection_timeout=cfg.read_timeout_seconds)
    httpd.daemon_threads = True
    original_close = httpd.server_close
    def close_with_upstream():
        gw._stop.set()
        close = getattr(gw.impl, 'close', None)
        if close:
            close()
        original_close()
    httpd.server_close = close_with_upstream
    gw.server = httpd
    return gw


def run(cfg: Config, quiet: bool = True, *, stop_file=None, ready_file=None) -> None:
    gw = serve(cfg, quiet=quiet)
    port = gw.server.server_address[1]
    gw.log(f"listening on http://{cfg.host}:{port} upstream={gw.upstream_name}")
    finished = threading.Event()

    def watch_stop():
        while not finished.wait(0.2):
            if stop_file.is_file():
                gw.server.shutdown()
                return

    try:
        if stop_file is not None:
            threading.Thread(target=watch_stop, daemon=True).start()
        if ready_file is not None:
            ready_file.touch(exist_ok=False)
        gw.server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        finished.set()
        stop = getattr(gw, "_stop", None)
        if stop:
            stop.set()
        for at in gw.active.all():
            gw.cancel_turn(at.session_id, at.turn_id, "shutdown")
        gw.server.server_close()
        gw.log("gateway stopped")
