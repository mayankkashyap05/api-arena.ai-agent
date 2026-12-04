# Track A — Arena upstream status

**ARENA_UPSTREAM_BLOCKED**

## What was checked in Phase 3

- Public documentation review (Claude Code gateway pages, Anthropic protocol
  docs, OpenAI docs, MCP spec). **No public documentation establishes an
  authorized external Agent Mode integration interface outside the official
  inference API.**
- No Arena endpoint was contacted. No browser automation attempted. No
  credentials or session material inspected.
- The gateway's upstream interface is deliberately provider-independent and
  has **one** implementation: the deterministic mock.

## What would unblock it (all must be true)

1. Arena documents (or contracts) an authorized programmatic channel to Agent
   Mode that a third-party gateway may use.
2. That channel accepts **external tool definitions** and returns **structured
   tool requests** with stable call ids.
3. That channel accepts **correlated external tool results** and **continues**
   reasoning from the same state.
4. **Hosted execution can be excluded** so that no tool runs in Arena's sandbox.
5. Streaming and cancellation semantics are specified for that channel.
6. Integration terms permit local-gateway use (including the Windows desktop
   client scenario).

Until then: an Arena adapter is **not implementable**, and any wire format would
be invented. `docs/../PROVIDER_TECHNICAL_QUESTIONNAIRE` content is reproduced in
`docs/provider-questionnaire.md` — only the user may decide to submit it.
