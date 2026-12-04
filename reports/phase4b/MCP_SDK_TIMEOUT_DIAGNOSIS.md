# Official MCP SDK timeout diagnosis

Codex's CPython 3.13.3 child with MCP SDK 1.27.0 reaches event-loop construction and stalls in the Windows Proactor loop's internal socket pair. The diagnostic observed a loopback bind and connect attempt, then captured a stack blocked in `socket.accept` inside `_fallback_socketpair`. An SDK-free asyncio probe and an even smaller socket-pair probe stalled at the same point. Each probe was terminated at its six-second deadline.

The SDK coroutine did not start in Codex. It never launched the fixture process and did not reach initialization, discovery, invocation or transport closure. The protocol fixture independently passed seven JSON-RPC stdio tests.

```powershell
python scripts/phase4b-mcp-diagnostics.py --output reports/phase4b/MCP_SDK_PROBE_CODEX_DETAILS.json
python -m unittest -v tests.phase4a.mcp_interop.FixtureJsonRpc
```

[Probe events with process IDs, times and Python stack traces](MCP_SDK_PROBE_CODEX_DETAILS.json)

## Ordinary Windows resolution

The same Python 3.13.3 and official MCP SDK 1.27.0 passed the socket-pair, asyncio and SDK probes in ordinary PowerShell. The SDK launched the Python fixture, initialized protocol, listed `fixture_value`, returned `{"key":"answer","value":42}`, and closed the session, transport and event loop. The official group E test also passed. This validates that the earlier stall was tied to the execution context before the fixture started. [Full lifecycle stages](ordinary-validation-retry/MCP_SDK.json)
