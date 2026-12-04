# Bug-fix report (Phase 4A)

Sources: `reports/phase4a/review-reproduction.json` (reproduction at the unmodified
baseline) and `reports/phase4a/acceptance-report.md` (per-issue acceptance).

| # | Defect (as observed at baseline `b979965`) | Fix | Regression tests |
|---|---|---|---|
| A | Mock needed `_scenario`/`X-Mock-Scenario`; real clients got plain text | `upstream/lab.py` profile driven by the client tool registry + prompt keywords; `_scenario` explicitly test-only | `lab_profile.py` (29) |
| B | No session header → `404 unknown_call_id` | documented `x-claude-code-session-id` or stateless call-id bucket | `sessions.py` (8) |
| C | History replay → `409 duplicate_result` | replay-aware `submit_result → (call, replayed)` | `lab_profile.py::HistoryReplayAndIdempotency` (8) |
| D | `tool_use` block + 9 deltas emitted before validation | `GatedToolStream` validates before any tool block | `lab_profile.py::GatedStreaming` (5), `http_hardening` |
| E | Divergent cancel paths; disconnect leaked producers | single `cancel_turn()` primitive | `cancellation.py` (9) |
| E2 | *(found during real-CLI run)* clean EOF after `message_stop` was treated as a disconnect, cancelling the fresh tool call → every continuation `409 late_result_after_cancel` | `ActiveTurn.completed` + writer marks completion; watcher ignores post-terminal EOF | `cancellation.py::test_clean_stream_end_keeps_pending_tool_call_alive`, CLI native-Read round-trip |
| F | hard-coded `/home/user/review/api-anything`, `node<22` assumption, baked distro string, unsafe PS scripts | dynamic discovery/env metadata, Node probe, new `windows/` package | `portability.py` (10) |
| G | single "98/98" hid an SDK dependency | groups A–F with skip reasons, repeats, flake detection | `scripts/run-tests.py` |

## Notable implementation bugs found and fixed while building Phase 4A

1. **Queue termination vs idle tick.** `BoundedQueue.get()` returned `None` for both
   "empty for 50 ms" and "stream finished", so the writer could not tell them apart and
   heartbeats/termination were ambiguous. Fixed with an explicit END sentinel and
   `force_put()` for terminal frames.
2. **Duplicate `cancel()` definition in `BoundedQueue`** (second silently shadowed the
   first) — merged.
3. **`submit_result` signature drift** — callers still used the Phase 3 single-return
   form; all protocol adapters and the server were rewritten against `(call, replayed)`.
4. **Lab keyword precedence** — "read lab-fixture.txt" matched the generic `fixture`
   keyword before the file verbs, so a native-Read test became an MCP test. File verbs
   now win; regression covered by `test_cc03_…` and `test_cc09_…` pairs.
5. **`_scenario` dropped in `make_request`** — the Phase 3 fixture's invalid-args scenario
   became unreachable; restored as an explicitly test-only selector.
6. **Cross-session probe leak** — a result submitted under another session was reported
   as `409`, confirming the call's existence. Now `404 unknown_call_id`, with the owner
   record untouched.
