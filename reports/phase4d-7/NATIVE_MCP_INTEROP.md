# Phase 4E — Native MCP interop evidence + historical Desktop "Blocked" diagnosis

Date: 2026-12-04 · Runner: Linux sandbox (Python 3.11.2, Node v22.22.3)
Scope rule: everything below labeled VERIFIED_RUNTIME ran on this machine only.
Nothing here is a Windows or Claude Desktop execution claim.

## 1. What this repository now verifies (VERIFIED_RUNTIME, this machine)

All executed against `src/gateway/mcp/server.py` — the project-owned read-only
fixture MCP server (`SERVER_ID = "phase4c-fixture-mcp"`, serverInfo name
`phase4c-fixture-mcp`, version 0.2.0) — never against any third-party server.

| Suite (runner group) | Class | Tests | Result |
|---|---|---|---|
| A | `FixtureJsonRpc` (stdlib newline-delimited JSON-RPC over stdio) | 7 | PASS |
| A | `AuditEvidence` (sanitized JSONL audit via `ARENA_FIXTURE_AUDIT_FILE`) | 3 | PASS |
| A | `McpSeparation` (gateway core never imports the MCP server) | 1 | PASS |
| A | `McpSelectionContracts` (BUG-03 regression: exact-name selection, no loose matching) | 7 | PASS |
| A | `McpContinuationContracts` (CC-06/CC-08/CC-10 MCP result continuation) | 13 | PASS |
| E | `OfficialMcpSdk` (real `mcp` Python SDK: initialize → tools/list → call_tool) | 1 | PASS |

The Group E test is the strongest interop statement available in this sandbox:
it spawns the fixture server as a subprocess, completes the MCP handshake with the
**official SDK** (`mcp.client.stdio.stdio_client`), lists tools, and receives
`fixture_value{key:"zero"} → 0` over the wire. Verified 2026-12-04 as part of the
ABCE battery (E: 1 passed, 0 skipped — `reports/tmp/phase4f-full/test-groups.json`).

Hardening added with BUG-03 (commit `e76a9ac`) and exercised by `AuditEvidence`:

* `initialize` now reports the stable id `phase4c-fixture-mcp` (was an unnamed
  build), so a client can attribute responses to this project's server.
* Every invocation appends a sanitized JSONL audit record (tool name, key name,
  call-id shape, outcome — never argument values) to `$ARENA_FIXTURE_AUDIT_FILE`;
  invalid key names are audited with `key=None` so even rejected calls are visible.
* Audit writes are best-effort (`try/except OSError`): a read-only audit path can
  never break the MCP response path.
* The invocation id is taken from `_meta` when the client sends one, so a real
  client's correlation id survives into the audit record.

## 2. Historical Desktop MCP "Blocked" — diagnosis status

Source of record: `reports/phase4c/NATIVE_EXECUTION_REPORT.md` §"MCP Blocked
operation and CC-01 follow-up" (Windows machine, Claude Desktop session).

Facts already established there (historical, on the user's machine):

* Desktop discovered the tool as `mcp__phase4c-fixture__fixture_value` — discovery
  and naming worked.
* The operation card showed **Blocked**; the fixture audit file was absent, so the
  handler never recorded an invocation. The block happened client-side, before any
  request reached the server.
* A separate local stdio init + `tools/list` smoke check succeeded on that machine,
  proving process + transport were functional; it did not prove Desktop execution.

What changed in this change set that is relevant to a retry:

1. **BUG-03 fix** removed loose substring tool selection on the gateway side
   (`"echo" in name.lower()` preference deleted); selection is now exact and
   case-sensitive. This fixes gateway-side misrouting, but the Desktop block
   occurred before gateway-side selection — it does **not** by itself explain or
   fix the card.
2. **Server identity is now stable** (`phase4c-fixture-mcp` in serverInfo). If
   Desktop cached an older, differently-identified server definition, a fresh
   session will pick up the new identity instead of a stale one.
3. **The audit file is now mandatory evidence**: on a retry, the presence or
   absence of `ARENA_FIXTURE_AUDIT_FILE` records cleanly separates
   "Desktop never sent the request" (Blocked at approval/dispatch, as observed in
   Phase 4C) from "server received and rejected" (audit record with outcome).

Honest classification:

| Item | Level |
|---|---|
| Local stdio interop with official SDK (Linux) | VERIFIED_RUNTIME, PASS |
| Fixture audit sanitization (Linux) | VERIFIED_RUNTIME, PASS |
| Gateway-side MCP selection contracts (Linux) | VERIFIED_RUNTIME, PASS |
| Root cause of the Windows Desktop "Blocked" card | **NOT_TESTED / BLOCKED** — no Windows or Claude Desktop in this sandbox; the Phase 4C observation stands as the last evidence |
| Any Desktop retry after these fixes | NOT_TESTED — acceptance steps are in `CODEX_HANDOVER.md` (user's Windows machine); never automate or bypass the client approval UI |

Per the work order, the historical Desktop behavior is diagnosed as far as the
available evidence allows (client-side block before server receipt, since the
audit file was absent while the transport smoke test passed), and no root cause
is asserted beyond that.
