"""A disposable client that exercises the client-mediated tool lifecycle
through the gateway using raw HTTP (no SDK).

Flow (Anthropic surface):
 1. POST /v1/messages with tools + a prompt -> gateway returns tool_use
 2. this client "executes" the tool locally (deterministic fixture) or denies it
 3. POST /v1/messages again with tool_result -> gateway returns continuation
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

BASE = os.environ.get("GW_BASE", "http://127.0.0.1:8787")
TOKEN = os.environ.get("GW_TOKEN", "")


def _req(method: str, path: str, body=None, headers=None, timeout=30):
    url = BASE + path
    data = json.dumps(body).encode() if body is not None else None
    h = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}
    if headers:
        h.update(headers)
    r = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            raw = resp.read()
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        raw = e.read()
        return e.code, json.loads(raw) if raw else None


def main():
    from fixtures.tools import ANTHROPIC_TOOLS, FIXTURE_VALUES

    # Step 1: ask for a tool call
    status, msg = _req("POST", "/v1/messages", {
        "model": "mock-claude-model",
        "max_tokens": 256,
        "messages": [{"role": "user", "content": "read fixture alpha"}],
        "tools": ANTHROPIC_TOOLS,
        "_scenario": "tool_one",
    })
    assert status == 200, msg
    tu = [b for b in msg["content"] if b["type"] == "tool_use"]
    assert tu, msg
    block = tu[0]
    call_id, name, args = block["id"], block["name"], block["input"]

    # Step 2: client-side execution decision (the client owns this)
    value = FIXTURE_VALUES[args["key"]]

    # Step 3: submit the result and request continuation
    status2, msg2 = _req("POST", "/v1/messages", {
        "model": "mock-claude-model",
        "max_tokens": 256,
        "messages": [
            {"role": "user", "content": "read fixture alpha"},
            {"role": "assistant", "content": msg["content"]},
            {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": call_id,
                 "content": json.dumps({"key": args["key"], "value": value})}
            ]},
        ],
        "tools": ANTHROPIC_TOOLS,
        "_scenario": "tool_continue",
    })
    assert status2 == 200, msg2
    text = "".join(b.get("text", "") for b in msg2["content"] if b["type"] == "text")
    print(json.dumps({"call_id": call_id, "value": value, "continuation": text}, indent=2))


if __name__ == "__main__":
    main()
