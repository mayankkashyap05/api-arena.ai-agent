# API Anything — suitability and reuse decision

**Decision: D (source of reusable patterns) + B (at most a reusable *client-side*
HTTP-operation executor), with E (excluded from the inference-gateway core).**

| Option | Verdict | Why |
|---|---|---|
| A. Core inference gateway component | **NO** | It has no inference route, no chat/messages protocol translation, no LLM turn state, no SSE response encoder. `src/serve.ts` only exposes operation tools over MCP/REST. |
| B. Reusable HTTP operation component | **MAYBE (peripheral)** | If, in a future phase, the local harness needed a generic "call this HTTP API as a tool" executor, API Anything's operation spec (`src/spec.ts`) + self-healing (`src/heal.ts`) + browser capture (`src/browser.ts`) are genuinely useful — for a *tool*, not for the *model loop*. |
| C. Optional local MCP server | **MAYBE (as a tool provider to the client)** | `api-anything mcp` is a working stdio MCP server; Claude Code could consume it directly as one of its MCP servers. That is *Claude-Code-side*, not gateway-side. Note the 3 s/10 s/32 MiB limits make it a poor fit for long-polling APIs. |
| D. Reusable schema/validation patterns | **YES** | The zod-based spec schemas and the "preserve the user's spec, validate at the boundary" pattern informed `src/gateway/registry.py`. No code copied. |
| E. Excluded from inference core | **YES** | Different problem class; forcing it in would add 34k LOC + 6 runtime deps + Playwright + a Node 22 requirement to solve a problem it doesn't solve. |

## What would have to be built regardless

- Protocol adapters (Anthropic/OpenAI) — **we built them** (~900 LOC, stdlib).
- Conversation/turn/session state + tool-call state machine — **we built it**.
- Streaming encoder with heartbeats, backpressure, cancellation — **we built it**.
- Correlation/idempotency/duplicate rejection — **we built it**.
- Auth, loopback enforcement, redaction — **we built it**.

## What API Anything could not contribute even with modification

- **3 s idle / 10 s max stream bounds** are architectural to its reader
  (`src/stream.ts:13,20`) and documented as intentional. Making them
  configurable is a small patch, but the reader still *collects* events into a
  returned list (`parseEventStream`) rather than *forwarding* them to a client;
  incremental forwarding would be new code, not a configuration change.
- Its session store is a cookie vault; it does not model turns, tool calls, or
  idempotency keys.
- No Arena awareness (verified: zero `api.arena.ai` references in `src/`).

## Maintenance-burden verdict

Reusing API Anything in the gateway core is **negative value**: it would import
Playwright and a Node-22 floor to obtain none of the required components.
Adopting it **as a Claude-Code MCP tool provider** is plausible and orthogonal
(Phase 4 option), subject to re-baselining against a Node 22 runtime.
