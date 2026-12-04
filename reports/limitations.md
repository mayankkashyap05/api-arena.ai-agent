# Limitations (stated plainly)

1. **The upstream is a mock.** Not a model, not an agent, not Arena. `/health`
   reports `is_mock: true`, `is_real_model: false`, `is_arena: false`.
2. **No Arena integration exists or is implied.** `ARENA_UPSTREAM_BLOCKED`.
3. **Claude Code CLI, Claude Desktop, Windows: NOT_TESTED.** No CLI here; Linux
   host; Desktop is Windows-only. Plans/procedures only.
4. **Protocol subsets, not parity.** Thinking blocks, prompt caching, batch,
   files, legacy Chat `functions`, Responses background/stored-state/server
   tools: not implemented (most are rejected explicitly).
5. **Token accounting is a character heuristic** for the mock, not a tokenizer.
   `count_tokens` is documented as an estimate.
6. **No exactly-once guarantee.** Message-level dedupe only; a lost response +
   client retry can re-run a tool. The real fix is idempotent client tools.
7. **Sessions are in-memory.** Restart loses state; TTL purge is best-effort
   (sweep every 5 s). Multi-process sharing is not supported.
8. **Backpressure policy is simple**: the producer thread blocks on a bounded
   queue. No adaptive shedding; a dead-slow consumer eventually triggers the
   stream watchdog (`stream_max_seconds`).
9. **Disconnect detection latency ≈1 s** (poll interval). The turn is then
   cancelled server-side; the mock observes cancellation at its next step.
10. **Windows: no test evidence**, despite complete scripts and docs.
11. **API Anything was not installed/run** (Node 20.20.2 < required 22.13.0);
    its assessment is static-source only.
12. **Apache-style multipart `text/event-stream` edge cases** (BOM, CR-only
    line endings, retry fields beyond spec) are handled per WHATWG rules in the
    harness parser but not exhaustively fuzzed.
13. **Concurrency is thread-per-connection** (ThreadingHTTPServer). Fine for a
    local gateway; not tuned for hundreds of parallel sessions.
