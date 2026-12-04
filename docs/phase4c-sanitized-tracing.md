# Phase 4C sanitized lifecycle tracing

Tracing is disabled by default. To enable it for one ordinary Windows gateway start, pass `-TraceLifecycle` to `windows/START-GATEWAY.ps1`. The launcher writes `gateway-lifecycle.jsonl` inside the existing private state directory. This requires a gateway restart; do not restart a currently working Phase 4C process without coordinating it first.

Each event contains a UTC timestamp, random per-request ID, and (when available) a session hash computed with a process-random salt. Event-specific fields may include model ID, streaming flag, deterministic lab scenario, client tool count, emitted tool name and call ID, schema validation outcome, result acceptance/error status, canonical result hash, replay status, cancellation flag, and terminal outcome.

The trace does not store authentication credentials, raw session IDs, prompts, system instructions, tool arguments, file contents, or MCP credentials. A tool result is represented only by its SHA-256 digest. Session hashes are not stable across gateway restarts.

The trace file inherits the owner-only DACL of the existing state directory. If the optional trace file cannot be appended, tracing disables itself and the request continues; tracing does not alter tool execution or client permissions.
