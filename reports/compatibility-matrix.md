# Compatibility matrix — nine independent evidence levels

Legend: ✅ done / observed · ⬜ not done · n/a not applicable
**Rule enforced throughout: a lower level never implies a higher one.**

| Feature | Designed | Implemented | Unit-tested | HTTP-tested | SDK-tested | CC CLI-tested | Desktop-tested | Windows-tested | Arena-tested |
|---|---|---|---|---|---|---|---|---|---|
| Authentication (bearer, x-api-key, conflict, redaction) | ✅ | ✅ | ✅ | ✅ | ✅ | ⬜ | ⬜ | ⬜ | n/a |
| Model discovery (`/v1/models`) | ✅ | ✅ | ✅ | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | n/a |
| Non-streaming text (all 3 protocols) | ✅ | ✅ | ✅ | ✅ | ✅ | ⬜ | ⬜ | ⬜ | n/a |
| Streaming text (all 3 protocols) | ✅ | ✅ | ✅ | ✅ | ✅ | ⬜ | ⬜ | ⬜ | n/a |
| Tool schemas (client-declared, preserved) | ✅ | ✅ | ✅ | ✅ | ✅ | ⬜ | ⬜ | ⬜ | n/a |
| Tool-use requests (all 3 protocols) | ✅ | ✅ | ✅ | ✅ | ✅ | ⬜ | ⬜ | ⬜ | n/a |
| Tool-result continuation | ✅ | ✅ | ✅ | ✅ | ✅ | ⬜ | ⬜ | ⬜ | n/a |
| Multiple tool calls | ✅ | ✅ | ✅ | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | n/a |
| Sequential dependent tool calls | ✅ | ✅ | ✅ | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | n/a |
| Error propagation | ✅ | ✅ | ✅ | ✅ | ✅ | ⬜ | ⬜ | ⬜ | n/a |
| Argument validation (schema) | ✅ | ✅ | ✅ | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | n/a |
| Result validation (malformed/oversize/error-result) | ✅ | ✅ | ✅ | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | n/a |
| Duplicate protection / idempotency | ✅ | ✅ | ✅ | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | n/a |
| Cancellation (graceful close, late-result rejection, disconnect) | ✅ | ✅ | ✅ | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | n/a |
| Session isolation / TTL / restart | ✅ | ✅ | ✅ | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | n/a |
| MCP (minimal stdio lifecycle) | ✅ | ✅ | ✅ | n/a | ⬜ | ⬜ | ⬜ | ⬜ | n/a |
| Permission preservation (client owns approval) | ✅ | ✅ (deny/result-after-denial enforced) | ✅ | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | n/a |
| Native Windows execution | ✅ (plan) | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | n/a |
| Official Arena API exclusion (no `api.arena.ai` reachable in src) | ✅ | ✅ | ✅ (static check n=source) | ✅ (audit hook: zero external connects) | n/a | n/a | n/a | n/a | n/a |
| **Arena Agent Mode upstream** | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | **BLOCKED** |

## Evidence index

- HTTP-level: `reports/test-results.md` (98 executed tests over real sockets).
- Timing/incrementality: `reports/streaming-evidence.md`.
- Source checks: tests `s1–s5`, `x1–x6`.
- No row above claims Claude Code, Desktop, Windows or Arena evidence.
