# Security assessment

Scope: the **local gateway prototype**. Verified items are backed by executed
tests; unverified items are named as such.

| Control | Status | Evidence |
|---|---|---|
| Loopback-only binding | **VERIFIED** | `Config.validate()` raises on `0.0.0.0`/`192.168.x`/`::` (tests `s4`, `n1`) |
| Authentication required (bearer / x-api-key) | **VERIFIED** | tests `c1, c2, c4, c6`; `/health` is the documented exception |
| Conflicting credentials rejected | **VERIFIED** | test `c5` (400 `conflicting_credentials`) |
| Failed auth creates no session | **VERIFIED** | test `c7` (subsequent session op 404) |
| Token never echoed in errors | **VERIFIED** | test `c8`; `redact()` test `s5` |
| No external network egress | **VERIFIED in-process** | `sys.addaudithook` records `socket.connect` to non-loopback; test `n4` asserts none. *Caveat: this watches the Python process only; it is not a kernel firewall and does not cover other processes on the host.* |
| No `api.arena.ai` / provider endpoints in source | **VERIFIED (static)** | test `s2` regex over `src/**/*.py` |
| No hidden provider fallback | **VERIFIED** | `GATEWAY_UPSTREAM=none` → 503 `upstream_unavailable` (test `n5`) |
| No shell execution surface | **VERIFIED (behavioral)** | test `n6` — command-shaped payload cannot create a file; no route shells out |
| No remote filesystem exposure | **VERIFIED (by construction)** | no route reads/writes user paths; gateway writes nothing (test `n8` diffs the tree) |
| Request size limits | **VERIFIED** | 1 MiB body cap (test `n3`, with drain-before-413), 64 KiB tool-arg cap (test `j7`) |
| Bounded streaming buffers | **VERIFIED** | `BoundedQueue(maxsize=queue_max)`, producer blocks (test class E) |
| Malformed JSON handled | **VERIFIED** | tests `d8`, `mcp o4` |
| Schema validation of tool args | **VERIFIED** | tests `j1–j9` |
| Duplicate result protection | **VERIFIED** | test `d7`, `l*` |
| Cancellation & late-result rejection | **VERIFIED** | tests `e8`, `l1` |
| Clean shutdown | **VERIFIED** | `Gateway.shutdown_all()`; every test class stops its server; no listener survives the suite |
| Conversation content not logged | **VERIFIED (default)** | quiet mode logs route + status + turn ids only; `redact()` on log strings |
| Windows ACL / service hardening | **NOT_TESTED** | no Windows host available |
| TLS for the gateway itself | **NOT IMPLEMENTED** | loopback HTTP; local reverse proxy recommended if a client requires TLS (docs/claude-desktop-test-plan.md) |
| Exactly-once external side effects | **NOT GUARANTEED** | the gateway deduplicates **messages**, not external effects. A client retry after a lost response can re-execute a tool. Documented in `reports/limitations.md`. |

## Threat-model notes

- **Data in transit** stays on loopback; if a client insists on HTTPS, terminate
  locally with a user-scoped trusted cert (never disable verification).
- **Secrets**: tokens are generated with `secrets.token_urlsafe`, compared with
  `hmac.compare_digest`, never persisted by the gateway, and redacted in logs.
- **Supply chain**: zero runtime dependencies. Dev-only `anthropic`/`openai`
  SDK pins exist solely for SDK-conformance tests and are not imported by `src/`.
