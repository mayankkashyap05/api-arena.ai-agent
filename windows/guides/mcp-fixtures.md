# Fixture MCP server (harmless, read-only)

`src/gateway/mcp/server.py` is a **test fixture**: one tool, `fixture_value`, returning
`{"key":"answer","value":42}` or `{"key":"zero","value":0}`. No shell, no filesystem,
no network. It exists to prove the MCP lifecycle end-to-end.

## Manual smoke test (any OS)

```powershell
'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"ps","version":"0"}}}' | python .\src\gateway\mcp\server.py
```

## Register with Claude Code

Project-scoped `.mcp.json` in the directory you run `claude` from:

```json
{
  "mcpServers": {
    "phase4a-fixture": {
      "command": "python",
      "args": [".\\src\\gateway\\mcp\\server.py"]
    }
  }
}
```

Then `claude -p "call the phase4a-fixture fixture_value tool with key answer"`.

## Register with Claude Desktop

See [`claude-desktop.md`](claude-desktop.md) (absolute path required).

## Evidence levels

* **VERIFIED_RUNTIME** — stdlib JSON-RPC client + official `mcp` Python SDK 2.3.0
  both complete initialize → tools/list → tools/call.
* **NOT_TESTED** — a real Claude Code/Desktop client invoking it (no MCP server was
  wired into the CLI run in this build).
