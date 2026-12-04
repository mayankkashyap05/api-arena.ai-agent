# Windows streaming evidence

**BLOCKED at TCP connect.** The foreground Python gateway bound an ephemeral `127.0.0.1` socket in 0.528 s during the Windows probe. A direct `http.client.HTTPConnection` for `GET /health` returned WinError 10013 after 0.011 s. A same-process raw socket probe reproduced the denial. The sanitized startup and shutdown timestamps are recorded in [Windows smoke evidence](WINDOWS_SMOKE_EVIDENCE.json).

This run produced zero observed SSE frames. Time to first event, frame spacing, UTF-8 on the wire, stream ordering, validated tool arguments, heartbeat timing, long pauses, cancellation delivery, disconnect handling, slow consumer behavior and memory bounds under network load remain unverified on Windows. In-process frame generation and queue tests contribute unit-level evidence.

When loopback is available, timestamp each frame as read by an unbuffered client. Record content-block and terminal events for Messages, incremental chunks and terminal marker for Chat Completions, and named semantic events for Responses. Validate disconnect and cancel separately and capture active-turn counts and process memory during the slow-consumer case.

## Captured ordinary Windows SSE

An authenticated Windows socket to the packaged gateway returned HTTP 200. The first `message_start` arrived at 15.99 ms and the first content delta at 30.58 ms. Seventeen deltas arrived through 284.46 ms. The `message_delta` and `message_stop` followed at 284.51 ms. The core tests also exercised cancellation and heartbeat behavior in ordinary Windows. [Per-event elapsed times](ordinary-validation-retry/VALIDATION.json)
