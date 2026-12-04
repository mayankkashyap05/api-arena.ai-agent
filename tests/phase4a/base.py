"""Shared setup for Phase 4A tests: lab gateway on an ephemeral loopback port."""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "src"))

from gateway.config import Config            # noqa: E402
from gateway.server import serve            # noqa: E402
from gateway.protocols import anthropic as p_anthropic  # noqa: E402

TOKEN = "gtw_test_token_do_not_use_in_prod"
ADMIN = "gtw_admin_token_do_not_use_in_prod"

READ_TOOL = {"name": "Read", "description": "Read a file from the local filesystem.",
             "input_schema": {"type": "object",
                              "properties": {"file_path": {"type": "string"},
                                             "nonce": {"type": "string"}},
                              "required": ["file_path"], "additionalProperties": False}}
WRITE_TOOL = {"name": "Write", "description": "Write a file.",
              "input_schema": {"type": "object",
                               "properties": {"file_path": {"type": "string"},
                                              "content": {"type": "string"},
                                              "nonce": {"type": "string"}},
                               "required": ["file_path", "content"], "additionalProperties": False}}
FIX_READ = {"name": "fixture.read", "description": "Read a project MCP fixture (read-only).",
            "input_schema": {"type": "object", "properties": {"key": {"type": "string"}},
                             "required": ["key"], "additionalProperties": False}}
FIX_ECHO = {"name": "fixture.echo", "description": "Echo a value back (harmless).",
            "input_schema": {"type": "object", "properties": {"value": {"type": "string"}},
                             "required": ["value"], "additionalProperties": False}}


def run_gateway(upstream="lab", **overrides):
    """Return (gateway, base_url). Caller must shut it down via stop_gateway()."""
    import threading
    kw = dict(tokens=[TOKEN], admin_tokens=[ADMIN], port=0, upstream=upstream)
    kw.update(overrides)
    cfg = Config(**kw)
    cfg.validate()
    gw = serve(cfg, quiet=True)
    gw.server.handle_error = lambda request, client_address: None
    port = gw.server.server_address[1]
    threading.Thread(target=gw.server.serve_forever, daemon=True).start()
    return gw, f"http://127.0.0.1:{port}"


def stop_gateway(gw):
    try:
        gw.server.shutdown()
    finally:
        gw.server.server_close()


def collect_message(events, model="lab-mock-claude", mid="msg_test"):
    """Run a full event iterator through the Anthropic non-streaming collector."""
    return p_anthropic.nonstream(events, model, mid)


def tool_uses(message: dict):
    return [b for b in message.get("content", []) if b.get("type") == "tool_use"]


def tool_result_block(tool_use: dict, payload, is_error=False) -> dict:
    return {"type": "tool_result", "tool_use_id": tool_use["id"],
            "content": payload if isinstance(payload, str) else json.dumps(payload),
            **({"is_error": True} if is_error else {})}
