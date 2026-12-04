# MCP interoperability — what was tested, what was not

## Path A — Claude Code → local MCP server → local tool execution

**NOT_TESTED.** Requires Claude Code (absent). Note this path involves Claude
Code talking to an MCP server **directly**; it does not require our gateway.

## Path B — a gateway-project MCP server

**Implemented and tested over stdio** (`src/gateway/mcp/server.py`,
`tests/test_mcp_sdk.py`): initialize (protocol `2025-06-18`), notifications,
`tools/list` (one fixture tool with a JSON Schema), `tools/call` success and
error (`isError: true`), unknown method (-32601), unknown tool (-32602), parse
error (-32700) with recovery, and clean `shutdown`.

This proves a minimal, correct MCP lifecycle implementation in this project. It
does **not** prove any integration with Claude Code or Claude Desktop.

## Path C — API Anything as an MCP server

`api-anything mcp` is a stdio MCP server exposing operation tools. Because Node
here is 20.20.2 (< 22.13.0) it was **not executed**. Its role would be a
*tool provider to the client*, not a model server — see
`docs/api-anything-reuse-decision.md`.

## Explicit non-confusion

An MCP server is **not** a model inference server. Our gateway serves inference
protocols; the MCP fixture server serves tools. They are separate processes and
separate concerns.
