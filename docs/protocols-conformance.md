# Protocol conformance notes (documented vs implemented)

Sources consulted 2026-12-04 (see `docs/../reports/environment.json` recording tool versions):

- Claude Code gateway compatibility guide — `code.claude.com/docs/en/llm-gateway-protocol`
  - Anthropic Messages gateways are selected with `ANTHROPIC_BASE_URL`; inference posts to `/v1/messages?beta=true`; a `HEAD /api/hello` warm-up probe is expected; streaming must be relayed event-by-event with the full sequence through `message_delta`/`message_stop`; buffering stalls the client; SSE `ping` events keep long pauses alive.
- Claude Code connect guide — `code.claude.com/docs/en/llm-gateway-connect`
  - `ANTHROPIC_AUTH_TOKEN` (bearer) or `ANTHROPIC_API_KEY` (x-api-key); gateway base URL; `/status` verification.
- Anthropic streaming docs — `platform.claude.com/docs/en/build-with-claude/streaming`
  - event sequence `message_start` → `content_block_start`/`content_block_delta`/`content_block_stop` → `message_delta` → `message_stop`; `ping`; `error` mid-stream; `input_json_delta` partial JSON for tool_use.
- OpenAI Responses streaming — `developers.openai.com/api/docs/guides/streaming-responses`
  - semantic typed events (`response.created`, `response.output_text.delta`, `response.completed`, `response.function_call_arguments.*`).

| Contract point | Implemented? | Where verified |
|---|---|---|
| `/v1/messages` (+ `?beta=true` ignored query) | yes | `tests/test_anthropic.py` |
| `HEAD /api/hello` warm-up | yes | test `b5` |
| event-by-event relay, no whole-body buffering | yes | `reports/streaming-evidence.md`, tests `e1–e2` |
| full terminal sequence | yes | test `e1` |
| SSE comment pings during quiet periods | yes | test `e6` |
| `input_json_delta` partial JSON, validate at completion | yes | tests `e4`, `j*` |
| mid-stream `error` event | yes | test `e7` |
| OpenAI data-only chunks + `[DONE]` | yes | tests `g4`, `h1` |
| Responses typed events + `sequence_number` | yes | test `i3` |
| `function_call` id vs `call_id` vs response id | yes | test `i2` |
| Gateway must consume unknown beta headers without failing | yes | unknown fields ignored (test `d2` variants) |
