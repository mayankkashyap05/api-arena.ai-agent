# MCP integration evidence

| Level | Status | Observed result |
|---|---|---|
| Direct JSON-RPC over stdio | PASS | Seven Windows fixture cases exercised initialize, older version negotiation, discovery, tool execution, invalid inputs and RPC errors. The normal flow found one tool, `fixture_value`, then called it using `key=answer` and observed the result `{"key":"answer","value":42}`. |
| Official Python SDK | BLOCKED | Installed MCP SDK 1.27.0 stalled before completing the lifecycle. The final group E run enforced a 15 s subprocess timeout. Python socket-pair initialization also stalled in this sandbox. |
| Claude Code project MCP | PARTIAL | `claude.exe mcp list` read the disposable `.mcp.json`, identified the Python fixture command and reported pending approval in 1.552 s. CLI tool discovery and execution remain unverified. |
| Claude Desktop MCP | NOT_TESTED | No Desktop profile was modified. |

The fixture is a separate Python process launched with `python src/gateway/mcp/server.py` over newline-delimited stdio. Its current fixture protocol is 2025-06-18, with older supported versions negotiated by the server. The gateway runtime does not import the fixture server. The future client execution test must approve the single disposable server, match the tool name actually discovered by the client, and verify the behavior after stopping that fixture process.

## Execution-context recovery

The fixture passed seven direct Windows stdio cases again. In Codex, the standalone SDK diagnosis captured the Proactor event loop stalled in its TCP socket pair before launching the MCP fixture. The CLI approval finding remains separate. [SDK diagnostics](MCP_SDK_TIMEOUT_DIAGNOSIS.md) · [Fixture approval details](CLIENT_CONNECTIVITY_DIAGNOSIS.md)

## Official SDK verified in ordinary Windows

The installed SDK 1.27.0 completed initialization, tool discovery, a call returning 42, and clean shutdown using the same Python blocked in Codex. A separate interactive Claude Code run captures the named approval and native MCP fixture activity without relying on SDK success to infer CLI behavior. [Official SDK lifecycle](ordinary-validation-retry/MCP_SDK.json)

## Interactive Claude Code attempt

The project-scoped fixture was declared with the exact Python executable and fixture script. Claude Code exited successfully and the gateway saw an interactive Messages POST. There were no successful fixture-call audit entries or matching captured transcript blocks. **PARTIAL.** The evidence does not establish approval, discovery, or invocation of the MCP tool by Claude Code. [Interactive CLI report](CLI_MCP_INTERACTIVE.json)

## Phase 4C Desktop fixture update (2026-12-05)

The isolated `phase4c-fixture` server was discovered in Claude Desktop as `mcp__phase4c-fixture__fixture_value`, but its operation was shown as **Blocked**. The fixture audit file is absent. This is discovery/request visibility only, not MCP execution. The reason is unknown from available UI and gateway request-path logs. A local stdio initialize/tools-list smoke test succeeded, but does not establish Desktop execution. The current Phase 4C report specifies the scoped Manual-mode approval procedure; no unrestricted execution or external operation was enabled.
