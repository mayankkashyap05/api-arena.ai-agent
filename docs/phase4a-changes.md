# Phase 4A — what changed, and why

The Phase 3 code is preserved unmodified at git tag `phase3-baseline` (commit `b979965`).
Everything below is a deliberate replacement, not an incremental patch.

## Module map

| Module | Status | Purpose |
|---|---|---|
| `state.py` | rewritten | Call/turn/session model, replay-aware idempotency, stateless bucket, LRU caps |
| `lifecycle.py` | new | `TurnRegistry`; active turns with completion flag |
| `validators.py` | new | JSON-Schema-subset validation (types, required, enum, additionalProperties, size) |
| `registry.py` | rewritten | Thin tool-registry facade over validators |
| `streaming.py` | rewritten | `BoundedQueue` (END sentinel) + `GatedToolStream` |
| `server.py` | rewritten | Loopback HTTP, body hardening, sessions, streaming writer, admin routes |
| `config.py` | rewritten | Loopback enforcement, limits |
| `tokens.py` | new | Token generation, 0600 token files |
| `events.py` | patched | `ToolCallCompleted.invalid` |
| `upstream/lab.py` | new | `claude-code-lab` deterministic profile CC-01..CC-12 |
| `upstream/mock.py` | adapted | Phase 3 fixture; `_scenario` now explicitly test-only |
| `protocols/*.py` | rewritten | Anthropic Messages, OpenAI Chat, OpenAI Responses adapters |
| `auth.py`, `errors.py` | kept | Token auth (bearer or x-api-key), error shaping |

## Behavioural contract changes

1. **Idempotency.** `submit_result` → `(call, replayed)`. Identical replay is acked, not
   re-applied. Different payload → `409 conflicting_result`.
2. **Cancellation.** One primitive: `Gateway.cancel_turn()`. Transcripts in
   `reports/phase4a/test-groups.json` and the CLI cancel audit.
3. **Clean EOF ≠ disconnect.** A socket closed after the terminal frame leaves pending
   tool calls alive. Without this, Claude Code's own close made every continuation a
   `late_result_after_cancel` — caught during the real-CLI run and fixed.
4. **Tool gating.** No `tool_use` block reaches a client before its arguments validate.
5. **Sessions.** Documented `x-claude-code-session-id` or stateless call-id correlation.
6. **Cross-session results.** Reported as `unknown_call_id` (404) to avoid an existence
   oracle; ownership is still enforced.

## Streaming latency trade-off

Text deltas stream immediately. Tool blocks wait for the complete buffered arguments to
validate. Worst case: one extra round of buffering (≤ `max_tool_arg_bytes`, default
64 KiB) before the client sees the call. This is the price of never handing a client an
unvalidated tool call.

## Session semantics

* `x-claude-code-session-id` ≤ 4000 chars, stored truncated to 200.
* Stateless bucket shared by all header-less clients; correlation is by call id.
* Caps: 512 sessions (LRU), 2048 calls/session, turns pruned after 900 s.
* Per-session cancel never touches another session (test:
  `cancellation.py::test_cancelling_one_session_never_touches_another`).

## Security posture

* Loopback-only binding enforced in `Config.validate()` (`0.0.0.0`/LAN/`::` refused).
* Tokens: 32+ chars of entropy; env, file (0600 enforced), or explicit `--token` for
  tests. Admin routes need a **separate** admin token and 404 when unconfigured.
* Body ingestion: exactly one numeric `Content-Length`, no `Transfer-Encoding`, UTF-8
  enforcement, 1 MiB cap with bounded drain, real body deadline (408).
* Thread budget: `BoundedServer` semaphore (default 64) → excess connections get `503`.
* Logging: request line only (via `logging` module), credentials redacted; no bodies.
* No shell execution, no `eval/exec`, no outbound socket capability in `src/gateway`
  (asserted by `security.py`).
