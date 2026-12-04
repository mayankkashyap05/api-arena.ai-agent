# Architecture

## One diagram, no hand-waving

```
 client (Claude Code / test client / SDK)
   │  HTTP + SSE  (Anthropic Messages | OpenAI Chat | OpenAI Responses)
   ▼
┌────────────────────────── gateway (loopback only) ──────────────────────────┐
│ auth ─► protocol adapter ─► turn/session state ─► upstream interface        │
│           │                        │                     │                  │
│           │                        └─ tool-call state machine               │
│           │                           (pending/accepted/denied/cancelled)   │
│           └─ SSE encoder ◄── bounded queue ◄── producer thread              │
│                                   │                                         │
└───────────────────────────────────┼─────────────────────────────────────────┘
                                    ▼
                         deterministic mock upstream
                         (scripted events + random nonce)
```

## Key decisions

1. **Python 3 standard library only.** Node here is v20.20.2; API Anything pins
   `engines.node >= 22.13.0`. Rather than bypass the declared runtime, the
   independent protocol work is done in the available runtime. API Anything
   execution is marked BLOCKED.
2. **Upstream is an interface, not a provider.** `Upstream.produce(req)` yields
   internal events. Only `MockUpstream` implements it. `GATEWAY_UPSTREAM=none`
   returns an explicit 503 `upstream_unavailable`; there is **no fallback**.
3. **Streaming is producer → bounded queue → writer.** The producer runs in a
   thread and blocks when the queue is full (backpressure). The writer emits a
   heartbeat comment every `heartbeat_ms` when idle. A client disconnect (detected
   by a non-blocking `MSG_PEEK` poll, ~1 s latency) hard-cancels the turn.
   Admin cancel is *graceful*: the upstream observes the cancel and the encoder
   emits `content_block_stop → message_delta → message_stop` (Anthropic) so the
   client sees a complete, valid message.
4. **Turn-boundary tool loop.** Upstream requests are non-streaming tool requests
   in practice (Claude Code always streams; the tests cover both). Tool results
   arrive on the next client request inside `tool_result` (Anthropic),
   `role:"tool"` (Chat) or `function_call_output` (Responses), and are correlated
   by call id against the session's turn state.
5. **The gateway is not the tool executor and not the security boundary for
   tool permission.** It validates arguments against the client's schema and
   refuses invalid ones; execution and approval remain with the client.

## State model

```
Session (x-gateway-session / x-claude-code-session-id)
 └── Turn (per upstream request)
      └── ToolCall: STARTED → AWAITING_CLIENT → {ACCEPTED | ERROR_ACCEPTED | DENIED | CANCELLED | EXPIRED}
```

Terminal states are immutable. Duplicate results, unknown ids, late results
after cancellation, and results after denial are all rejected with explicit
409/404 codes. Sessions are in memory only and expire after `session_ttl_seconds`.

## Threat model (summary)

- Bind loopback only (validated at startup; non-loopback host raises).
- Bearer or x-api-key auth; conflicting credentials rejected.
- 1 MiB body cap, 64 KiB tool-arg cap, bounded stream queue.
- No shell execution surface exists in any route.
- No outbound connections: an in-process audit hook records any `socket.connect`
  to a non-loopback address; the test suite asserts none occur.
- Conversation content is never written to disk by the gateway.
