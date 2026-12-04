# Compatibility matrix — Phase 4A

Evidence codes: **VR** verified at runtime, **VS** verified in source (read), **VD**
verified against documentation, **NT** not tested, **BL** blocked, **NA** not applicable.

## Anthropic Messages surface

| Feature | Supported | Evidence | Notes |
|---|---|---|---|
| `POST /v1/messages` (non-stream) | yes | VR | content blocks, stop_reason, usage |
| `POST /v1/messages` (stream) | yes | VR | full event grammar incl. `message_stop` |
| `POST /v1/messages/count_tokens` | yes | VR | deterministic estimate, labelled as such |
| `GET /v1/models` | yes | VR | configured model ids only |
| `HEAD /api/hello` | yes | VR | startup probe |
| `anthropic-version` header | pass-through | VR | not interpreted |
| `anthropic-beta` header | pass-through | VR | **not** allowlisted (docs: header sets change) |
| `x-claude-code-session-id` | yes | VR | documented session identifier |
| Named `ping` events | yes | VR | `event: ping`, not comment-only |
| Tool use (`tool_use` / `tool_result`) | yes | VR | gated: validated before actionable |
| Reasoning / extended thinking | **no** | VD | explicit non-support in `/health` |
| Prompt caching | **no** | VD | beta headers pass through, semantics ignored |
| Server tools (web search etc.) | **no** | VD | rejected explicitly on Responses |

## OpenAI-compatible surface

| Feature | Supported | Evidence |
|---|---|---|
| `POST /v1/chat/completions` (JSON) | yes | VR |
| `POST /v1/chat/completions` (SSE, `[DONE]`) | yes | VR |
| Function/tool calling | yes | VR |
| `POST /v1/responses` (JSON + SSE, typed events) | yes | VR |
| `previous_response_id` / background | **no** | VR (400, explicit) |
| Built-in server tools | **no** | VR (400, explicit) |

## Client integrations

| Client | Status | Evidence |
|---|---|---|
| Official `anthropic` Python SDK 2.17.0 | PASS | VR (group B) |
| Official `openai` Python SDK 3.63.0 | PASS | VR (group B) |
| Claude Code CLI 2.1.197 (Linux, Node 20.20.2) | 9 PASS / 3 NOT_TESTED | VR (`cc-cli-results.json`) |
| Claude Desktop | **NOT_TESTED** | VD guide only |
| Official MCP Python SDK 2.3.0 (fixture server) | PASS | VR (group E) |
| Windows PowerShell package | static only | **NOT_TESTED** on Windows |

## Mock identity

All replies carry `[claude-code-lab deterministic mock (not Claude, not Arena)]`, and
`/health` reports `is_mock: true`, `is_real_model: false`, `is_arena: false`,
`supports_reasoning: false`, `supports_prompt_caching: false`.
The mock provides **no** Arena reasoning and **no** operational Arena API.
