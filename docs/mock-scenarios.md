# Mock profiles — Phase 4A

Two adapters exist. Both are fixtures; neither is a model.

## `lab` — `claude-code-lab` (default for client testing)

Selects CC-01…CC-12 from the **client-declared tool registry** plus keywords in the latest
user message. Never invents a tool the client did not supply, never executes tools, never
reads files or runs commands inside the gateway.

| Scenario | Trigger | Behaviour |
|---|---|---|
| CC-01 | default | identified plain text |
| CC-02 | "stream" | incremental text deltas |
| CC-03 | "read … file" + a read-class tool | `tool_use` with the client's tool name/schema |
| CC-04 | after a result arrives | echoes the client-returned nonce/value |
| CC-05 | "write/create … file" + write tool | disposable-path write request |
| CC-06 | result flagged `is_error` | acknowledges failure, **no retry** |
| CC-07 | "two tools" | two independent calls |
| CC-08 | "sequential"/"chain"/"then read" | read → dependent second call |
| CC-09 | "mcp"/"fixture" | fixture tool use; asks if ambiguous; refuses if absent |
| CC-10 | fixture tool supplied | harmless `fixture.echo` invocation |
| CC-11 | needed tool absent | clear "no compatible tool was supplied" |
| CC-12 | "cancel"/"cc-12" | slow 10 s stream, interruptible |

Identity: every reply starts with `[claude-code-lab deterministic mock (not Claude, not Arena)]`
and emits a `MockMarker` event internally.

## `mock` — Phase 3 fixture (kept for protocol tests)

Scenario names (`text`, `text_stream`, `quiet`, `invalid_args`, `huge_args`, `tool_one`,
`tool_multi`, `tool_sequential`, `interrupted`, `unicode`, `error`, `slow_long`). Selected
by the `_scenario` body field — **explicitly test-only**; real clients are never required
to send it (Issue A).

## `none`

Returns `503 upstream_unavailable` with an explicit message. There is no fallback to any
other provider, ever.
