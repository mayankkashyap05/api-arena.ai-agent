# MCP interoperability report — Phase 4A

Two **separate** evidence levels, never combined:

## 1. Fixture JSON-RPC client (stdlib) — VERIFIED_RUNTIME

`tests/phase4a/mcp_interop.py::FixtureJsonRpc` drives
`src/gateway/mcp/server.py` over newline-delimited stdio:

| Check | Result |
|---|---|
| initialize negotiation (2025-06-18 and older 2024-11-05) | PASS |
| serverInfo identity (`phase3-fixture-mcp`) | PASS |
| tools/list → exactly one tool `fixture_value` with `inputSchema` | PASS |
| tools/call → `{"key":"answer","value":42}` | PASS |
| unknown tool → JSON-RPC -32602 | PASS |
| invalid arguments → `isError:true`, no crash | PASS |
| parse error → -32700 | PASS |
| unknown method → -32601 | PASS |
| no shell/exec/write/delete/eval tool exposed | PASS |

## 2. Official MCP Python SDK 2.3.0 — VERIFIED_RUNTIME (group E)

`OfficialMcpSdk.test_sdk_lifecycle`: `stdio_client` + `ClientSession` completes
initialize → list_tools → call_tool(`fixture_value`, `{"key":"zero"}`) → `value == 0`.
Skipped **with reason** when the package is absent (clean environments).

## 3. Real Claude Code / Desktop clients — NOT_TESTED

No MCP server was wired into the Claude Code CLI run in this build, and Claude Desktop is
unavailable. The configuration files are provided
(`windows/guides/mcp-fixtures.md`, `windows/guides/claude-desktop.md`); no integration is
claimed without a captured client session.

## Separation guarantees

* The gateway core never imports `gateway.mcp` (asserted by test).
* The MCP fixture never executes tools, files or commands; it returns two constants.
* The gateway never proxies MCP; MCP client wiring is the client's own lifecycle.
