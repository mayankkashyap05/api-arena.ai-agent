# Claude Code CLI test plan

> **Status: NOT_TESTED.** The `claude` CLI is not installed in this environment
> (`command -v claude` → not found). Per project rules, no external inference or
> real credentials are used, and simulated CLI output is never presented as real.

## Objective

Prove that the mock-backed gateway can serve a real Claude Code CLI session
without Claude Code talking to any external provider, and with Claude Code
(retaining filesystem/shell/MCP/permissions) executing tools locally.

## Prerequisites

1. A machine with Node.js and `npm i -g @anthropic-ai/claude-code` (version
   recorded when run). Windows or WSL.
2. This gateway running on 127.0.0.1:8787 with a known token.
3. A **disposable** test workspace (e.g. `C:\tmp\cc-test` or `~/cc-test`).
4. Egress blocked except loopback, or a hosts-file blackhole for
   `api.anthropic.com`, to prove no direct calls. (Claude Code's fast-mode and
   WebFetch safety checks call `api.anthropic.com` directly per Anthropic docs;
   expect and document those probes, or disable those features.)

## Configuration (Anthropic Messages format)

```powershell
$env:ANTHROPIC_BASE_URL = "http://127.0.0.1:8787"
$env:ANTHROPIC_AUTH_TOKEN = "<gateway token>"
claude
```

Note the documented contract points from `llm-gateway-protocol.md`:
- inference POSTs go to `/v1/messages?beta=true`
- a `HEAD /api/hello` warm-up probe is expected (we answer it 200)
- streaming must be event-by-event with `message_delta`/`message_stop`

## Test matrix

| # | Test | Expected | Our gateway today |
|---|---|---|---|
| 1 | Connectivity | `/status` shows Anthropic base URL + auth token | likely (endpoints exist) |
| 2 | Plain text turn | mock sentence rendered | likely |
| 3 | Streaming | tokens appear progressively | likely (verified over raw HTTP) |
| 4 | Read-only native tool (e.g. Read) | Claude Code executes locally | **not exercised** — mock would need a tool-request scenario keyed to Claude Code's tool names |
| 5 | Approved file edit | Claude Code writes the file after permission prompt | not exercised |
| 6 | Permission denial | Claude Code refuses; nothing written | not exercised |
| 7 | Multi-step continuation | second tool round-trip completes | not exercised |
| 8 | MCP invocation | a configured local MCP server is called | not exercised |
| 9 | Cancellation (Ctrl-C) | stream aborts cleanly | plausible (graceful close verified) |

## Known protocol risks (documented, not hidden)

- Claude Code sends the **full** Anthropic feature set when `ANTHROPIC_BASE_URL`
  is set (adaptive reasoning, effort, context management, `anthropic-beta`
  values). Our adapter ignores unknown fields; that is safe, but **Claude Code's
  model-capability assumptions may produce requests we do not semantically
  satisfy**. A real evaluation must watch for 400s.
- The mocked upstream does **not** understand Claude Code's built-in tool names
  (`Read`, `Bash`, ...). A CLI test would need a scenario that emits a
  Claude-Code-shaped tool request, which is deliberately **not** implemented
  behind a fake "Arena" surface. This is Phase 4 work behind an authorized
  upstream, or a *separate* mock scenario explicitly labelled as such.

## What must never be claimed

A future green run of this plan against the mock proves **gateway protocol
fidelity**. It does not prove Arena compatibility.
