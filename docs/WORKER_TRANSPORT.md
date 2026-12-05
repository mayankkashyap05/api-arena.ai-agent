# Owned worker transport v1

This is implemented IPC and HTTP mediation, **not a real reasoning service**. Select `--upstream worker` or `GATEWAY_UPSTREAM=worker`. Stdlib Python 3.11+ only; same executable launches the owned Python module. No Node worker, network listener, user-configured command or provider credentials. Existing lab/mock/none remain available. ARENA_UPSTREAM_BLOCKED.

## Choice and ownership

Private inherited stdio pipes avoid another port, local token, HTTP server and Windows IPC dependency. One child per gateway starts lazily on the first request. Turns serialize under a cancellable, deadline-bounded lock; separate client sessions retain separate maps. This is a deliberately conservative acceptance transport, not high-throughput multiplexing.

The gateway owns HTTP request IDs and Store turn IDs. Worker command IDs are monotonically increasing integers per process. Provider session IDs are SHA-256 of gateway session plus credential/protocol/model scope, not raw user headers. Worker sequence numbers are strictly increasing per process, independent of command IDs. Worker call IDs are unique fixture-generated IDs, distinct from HTTP response/item IDs; Store and the worker both correlate results by call ID/name. The child PID is diagnostic only, never a process-kill authorization supplied by a client.

## Framing and schemas

UTF-8 JSON object, one LF-terminated record per message, max 2 MiB including newline. Private stdout is exclusively protocol; stderr discarded, no prompt logging. Codecs: `upstream/worker_wire.py`; request fields: `upstream/base.py`; mediation: `upstream/worker.py`; child: `upstream/owned_worker.py`.

Every command has **exactly** `{id: integer, op: string, payload: object}`. Every reply has `{id: matching integer, seq: next integer, kind: string, ...}`; additional fields are restricted as follows:

| Command / payload | Reply / additional fields |
|---|---|
| hello / `{version: 1}` | hello / `{version: 1, capabilities: ["text","streaming","external_tools","tool_results","sessions","cancellation"], identity: "owned-contract-worker-not-a-model"}` |
| open / `{session_id: string}` | opened / `{session_id: same string}` |
| turn / all UpstreamRequest fields except cancel_event | zero or more event replies, then end (no additional fields) |
| close / `{session_id: string}` | closed (no additional fields) |
| shutdown / `{}` | shutdown (no additional fields), then child exits |

Turn payload fields: `model`, `system`, `session_id`, `turn_id`, `nonce`, `scenario` are strings; `messages`, `tools`, `tool_results`, `history_tool_results` are lists; `tool_choice` is null/auto (including `{type:"auto"}`); other choices fail explicitly. `scenario` is compatibility input only; the worker does not use it for routing. Tools are `{name,description,input_schema}`. Result envelopes are exactly `{call_id:string,name:string,result:object,is_error:boolean}`. The worker retains call names, result digests, issued-request fingerprints and seen turn IDs, not a persisted conversation database. Full normalized conversation/system/tool input crosses the pipe on each turn.

Event reply has additional field `event: {class: string, data: object}`. `class` must be one of the ten constructors in worker_wire.EVENTS. `data` includes the matching `type` plus **exactly** the constructor fields and primitive types in `events.py`: response start (model/message_id/turn_id); text delta (text); call start (index/call_id/name); argument delta (call_id/partial_json); call complete (call_id/name/arguments/invalid); usage (input_tokens/output_tokens); terminal complete (stop_reason); failure (code/message/retryable); cancellation or mock marker (no extra fields). No arbitrary Python classes are deserialized. Start identity, ordering, unique call IDs and client-declared membership are checked at the mediator. Registry/GatedToolStream validates complete schemas before actionable downstream emission; the child also validates complete arguments. Usage from this fixture is an estimate, not provider usage.

Worker `error` replies carry `code`; the mediator rejects the operation with an explicit unavailable error, never fallback. Unknown/malformed fields, partial/oversized frames, non-finite JSON, duplicate sequence IDs, invalid handshakes and unexpected termination fail closed. `error` is not an execution-success acknowledgement.

## Continuation and uncertainty

Anthropic/Chat/Responses normalize to one content-block history; Responses function_call items are retained. Newly accepted, non-replay tool results belong to the current hop regardless of trailing placeholder messages or results split across trailing user messages. Historical accepted results do not become new instructions. The same owned lab logic executes in the child, not directly in transport tests. An additional narrow `owned-api-anything-health` fixture request selects exactly the declared call_operation with the isolated local-fixture/health arguments. The worker never invokes MCP/HTTP/filesystem tools itself.

The client/test client receives the structured call, executes it outside the gateway, and returns its actual result. Call IDs and error flags must match previously issued calls. Duplicate result replay and identical initial-request replay do **not** reissue operations. Identical args in distinct explicit client sessions are independent. A new instruction after prior tool history may legitimately repeat an operation.

No exactly-once guarantee. Headerless clients with identical initial transcripts in the same credential/protocol/model scope are conservatively treated as ambiguous retries; use independent documented client sessions or full histories. A restart loses volatile delivery knowledge: old results fail unknown-call validation, but a fresh initial request with no prior evidence cannot be distinguished from a legitimate new instruction. Do not retry uncertain side effects across restart.

## Bounds, failure and cancellation

Defaults: 10 s initialization/write/admission/turn deadline, 64 queued records, 10,000 events or 4 MiB per turn. Reads are on a bounded reader thread with deadline polling. Pipe writes run in a tracked writer thread; a blocked writer causes process termination and pipe closure. EOF/invalid JSON/queue flood/timeout fails without reconnect or retry. Sessions use Config TTL/max_sessions (default 3600 s/512); expiry is processed on the next admitted request with close acknowledgement. An expired identity is not silently reopened; bounded tombstones eventually require a deliberate gateway restart. Each child session permits at most 2048 turns.

**Cancellation v1 is process-scoped termination**, not a fictitious cooperative cancel acknowledgement: admin cancellation, client disconnect, generator abandonment or shutdown closes the generation with terminate/wait/kill fallback, closes pipes and joins tracked threads. Thus cancelling one active turn invalidates the shared worker and all provider sessions; subsequent calls return unavailable until deliberate gateway restart. This limitation is advertised here rather than claiming independent per-session cancellation. Session maps and queued responses are not resumed. Queued requests cancelled before dispatch do not terminate the active generation. There is no reconnect feature; refusal after a failed generation is the safe reconnection policy.

Normal gateway shutdown sends shutdown and waits, then performs bounded cleanup. Launchers continue to stop only the verified gateway process; they never accept a worker PID from HTTP as authority to kill an unrelated process. Unexpected force-kill is not equivalent to graceful shutdown: pipe EOF lets the cooperative owned child exit, but no OS-wide descendant containment guarantee is claimed.

## Evidence

`tests/phase4a/worker_transport.py` uses actual processes/private pipes and actual loopback HTTP, not direct fixture substitution. It covers lifecycle faults, bounded queue overload, cancellation, real MCP audit, replay and all three protocols' streaming/nonstreaming tool continuations. Official SDK worker subclasses run in Group B; actual API Anything MCP mediation runs in Group C. See Phase 9 V10 reports. Installed Windows Desktop remains external acceptance.

Protocol-subset note: Chat/Responses `is_error` on returned tool items is an existing local extension used by controlled denial/error tests, not a claim of standard OpenAI error-field parity. Native application-specific permission/cancellation/error representations must still be verified on the actual client.
