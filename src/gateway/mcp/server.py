"""Minimal, harmless MCP stdio server for interoperability testing.

This is NOT a production MCP server and exposes exactly one fixture tool.
It exists to prove the gateway project can speak the MCP lifecycle
(initialize -> tools/list -> tools/call -> shutdown) over stdio.

Protocol surface implemented (JSON-RPC 2.0 over newline-delimited stdio):
  initialize, notifications/initialized, tools/list, tools/call, shutdown, exit

Optional execution evidence: when ARENA_FIXTURE_AUDIT_FILE is set, every
fixture invocation appends one sanitized JSONL record (timestamp, pid, server
id, tool name, enum-constrained fixture key, invocation id when the client
supplies one, outcome, and a SHA-256 result digest). Audit writes are
best-effort: an unwritable audit file can never take the server down or alter
a tool result. No credentials, raw arguments or file contents are recorded.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone

PROTOCOL_VERSION = "2025-06-18"
SUPPORTED = {"2024-11-05", "2025-03-26", "2025-06-18"}
SERVER_ID = "phase4c-fixture-mcp"
TOOLS = [
    {
        "name": "fixture_value",
        "description": "Return a deterministic fixture value for a key. Test only.",
        "inputSchema": {
            "type": "object",
            "properties": {"key": {"type": "string", "enum": ["answer", "zero"]}},
            "required": ["key"],
            "additionalProperties": False,
        },
    }
]
VALUES = {"answer": 42, "zero": 0}


def _record_fixture_call(tool: str, key, result, is_error: bool, invocation_id=None) -> None:
    """Best-effort sanitized execution evidence; never raises.

    Records only: UTC timestamp, process id, fixture server identifier, tool
    name, the enum-constrained fixture key (None for any other input — raw
    arguments are never logged), a truncated invocation identifier when the
    client supplied one, the outcome, and a SHA-256 digest of the canonical
    result envelope (content is not retained).
    """
    path = os.environ.get("ARENA_FIXTURE_AUDIT_FILE")
    if not path:
        return
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "pid": os.getpid(),
        "server": SERVER_ID,
        "tool": tool,
        "key": key if isinstance(key, str) and key in VALUES else None,
        "invocation_id": str(invocation_id)[:64] if invocation_id is not None else None,
        "outcome": "error" if is_error else "ok",
        "result_digest": hashlib.sha256(
            json.dumps(result, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest(),
    }
    try:
        with open(path, "a", encoding="utf-8") as file:
            file.write(json.dumps(event, sort_keys=True) + "\n")
    except OSError:
        # The audit file is evidence, never a protocol dependency: an
        # unwritable location must not kill the server or change the result.
        pass


def _invocation_id(params: dict):
    """Best-effort client-supplied invocation identifier (MCP _meta)."""
    meta = params.get("_meta")
    if isinstance(meta, dict):
        for field in ("progressToken", "callId", "invocationId"):
            value = meta.get(field)
            if value is not None:
                return value
    return None


def _respond(msg_id, result=None, error=None):
    out = {"jsonrpc": "2.0", "id": msg_id}
    if error is not None:
        out["error"] = error
    else:
        out["result"] = result
    sys.stdout.write(json.dumps(out) + "\n")
    sys.stdout.flush()


def handle(req: dict) -> bool:
    """Return False to stop the loop."""
    method = req.get("method")
    msg_id = req.get("id")
    params = req.get("params") or {}
    if method == "initialize":
        requested = params.get("protocolVersion")
        # negotiate: echo the client's version when we can speak it, else our latest
        version = requested if requested in SUPPORTED else PROTOCOL_VERSION
        _respond(msg_id, {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_ID, "version": "0.2.0"},
        })
    elif method == "notifications/initialized":
        pass  # notification: no response
    elif method == "tools/list":
        _respond(msg_id, {"tools": TOOLS})
    elif method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        invocation = _invocation_id(params)
        if name != "fixture_value":
            _respond(msg_id, error={"code": -32602, "message": f"unknown tool {name!r}"})
        elif args.get("key") not in VALUES:
            # invalid-key attempts are audited without retaining the raw key
            _record_fixture_call("fixture_value", args.get("key"),
                                 {"error": "invalid arguments: key must be answer|zero"},
                                 True, invocation)
            _respond(msg_id, {
                "content": [{"type": "text", "text": "invalid arguments: key must be answer|zero"}],
                "isError": True,
            })
        else:
            result = {"key": args["key"], "value": VALUES[args["key"]]}
            _record_fixture_call("fixture_value", args.get("key"), result, False, invocation)
            _respond(msg_id, {
                "content": [{"type": "text", "text": json.dumps(result)}],
                "isError": False,
            })
    elif method == "shutdown":
        _respond(msg_id, {})
        return False
    elif method == "exit":
        return False
    elif msg_id is not None:
        _respond(msg_id, error={"code": -32601, "message": f"method not found: {method}"})
    return True


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            _respond(None, error={"code": -32700, "message": "parse error"})
            continue
        if not handle(req):
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
