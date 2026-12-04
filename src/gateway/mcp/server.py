"""Minimal, harmless MCP stdio server for interoperability testing.

This is NOT a production MCP server and exposes exactly one fixture tool.
It exists to prove the gateway project can speak the MCP lifecycle
(initialize -> tools/list -> tools/call -> shutdown) over stdio.

Protocol surface implemented (JSON-RPC 2.0 over newline-delimited stdio):
  initialize, notifications/initialized, tools/list, tools/call, shutdown, exit
"""
from __future__ import annotations

import json
import os
import sys

PROTOCOL_VERSION = "2025-06-18"
SUPPORTED = {"2024-11-05", "2025-03-26", "2025-06-18"}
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


def _record_fixture_call(result):
    """Optional evidence for an isolated Windows client run."""
    path = os.environ.get("ARENA_FIXTURE_AUDIT_FILE")
    if path:
        event = {"pid": os.getpid(), "parent_pid": os.getppid(), "tool": "fixture_value", "result": result}
        with open(path, "a", encoding="utf-8") as file:
            file.write(json.dumps(event) + "\n")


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
            "serverInfo": {"name": "phase3-fixture-mcp", "version": "0.1.0"},
        })
    elif method == "notifications/initialized":
        pass  # notification: no response
    elif method == "tools/list":
        _respond(msg_id, {"tools": TOOLS})
    elif method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        if name != "fixture_value":
            _respond(msg_id, error={"code": -32602, "message": f"unknown tool {name!r}"})
        elif args.get("key") not in VALUES:
            _respond(msg_id, {
                "content": [{"type": "text", "text": "invalid arguments: key must be answer|zero"}],
                "isError": True,
            })
        else:
            result = {"key": args["key"], "value": VALUES[args["key"]]}
            _record_fixture_call(result)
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
